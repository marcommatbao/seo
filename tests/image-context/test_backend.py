"""Isolated stdlib tests: execute route AST with fake services, no app/config/key imports."""
import ast
import asyncio
import json
from pathlib import Path
import sys
import types
import unittest
import unicodedata

SOURCE = Path(__file__).resolve().parents[2] / 'backend/app/api/routes/content_ai.py'


def load():
    tree = ast.parse(SOURCE.read_text())
    names = {'_sanitize_prompt_input', '_section_image_prompt', '_sse_event', '_workspace_image_stream', 'generate_section_image', 'enhance_article_images'}
    nodes = [n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name in names]
    for node in nodes:
        node.decorator_list = []
    ns = {'_unicodedata': unicodedata, 'json': json, 'asyncio': asyncio, 'Depends': lambda x: None,
          'get_current_active_user': None, 'Request': object, 'SectionImageRequest': object,
          'EnhanceImagesRequest': object, 'User': object}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(SOURCE), 'exec'), ns)
    return ns


class ImageContextTests(unittest.TestCase):
    def test_bounded_untrusted_redacted(self):
        ns = load()
        prompt = ns['_section_image_prompt']('Khác nhau?', 'DNS', '<script>steal()</script><p>Đổi NS so với sửa bản ghi DNS. admin@example.com 192.168.1.1 token=abc</p>' + 'x' * 4000)
        data = json.loads(prompt.split('SOURCE DATA: ')[1])
        self.assertLessEqual(len(data['section_context']), 2000)
        self.assertNotIn('steal()', prompt)
        for secret in ['admin@example.com', '192.168.1.1', 'token=abc']:
            self.assertNotIn(secret, prompt)
        self.assertIn('untrusted source data', prompt)
        self.assertIn('No embedded text', prompt)
        self.assertIn('NS', data['section_context'])

    def test_routes_exact_prompt_and_duplicate_indices(self):
        async def run():
            ns = load()
            calls = []
            async def generate_image(**kw):
                calls.append(kw)
                return types.SimpleNamespace(error=None, image_bytes=b'fake', mime_type='image/png', prompt=kw['prompt'] + ', actual provider suffix')
            async def persist(*args, **kw): return 'data:image/png;base64,ZmFrZQ=='
            class Response:
                def __init__(self, stream, **kw): self.body_iterator = stream
            ns.update(StreamingResponse=Response, _image_account_id=lambda workspace, user: 7)
            async def scoped(account, source):
                self.assertEqual(account, 7)
                async for item in source: yield item
            ns['_workspace_image_stream'] = scoped
            modules = {'app.services.imagen_service': types.SimpleNamespace(generate_image=generate_image),
                       'app.services.image_persistence': types.SimpleNamespace(persist_generated_image=persist)}
            from unittest.mock import patch
            with patch.dict(sys.modules, modules):
                payload = types.SimpleNamespace(heading_text='Hai lựa chọn khác nhau ở đâu?', article_keyword='DNS',
                    section_context='Đổi nameserver (NS) thay máy chủ DNS có thẩm quyền; sửa bản ghi DNS giữ nameserver.',
                    article_title='Đổi NS và sửa bản ghi DNS', img_prompt='', language='vi', text_policy='noText', workspace_id=1)
                response = await ns['generate_section_image'](None, payload, None)
                events = [json.loads(chunk[6:]) async for chunk in response.body_iterator]
                complete = events[-1]
                self.assertEqual(complete['prompt'], calls[-1]['prompt'] + ', actual provider suffix')
                self.assertIn('nameserver', calls[-1]['prompt'])
                self.assertNotIn('hosting', calls[-1]['prompt'].lower())
                payload.headings = [payload.heading_text] * 2
                payload.primary_keyword = 'DNS'
                payload.section_contexts = [payload.section_context, 'Sửa bản ghi MX cho email.']
                payload.img_prompts_map = {}
                response = await ns['enhance_article_images'](None, payload, None)
                events = [json.loads(chunk[6:]) async for chunk in response.body_iterator]
                images = events[-1]['images']
                self.assertEqual(events[-1]['total'], 2)
                self.assertEqual([i['index'] for i in images], [0, 1])
                self.assertEqual(images[1]['prompt'], calls[-1]['prompt'] + ', actual provider suffix')
                self.assertIn('MX', calls[-1]['prompt'])
        asyncio.run(run())

    def test_service_returns_exact_provider_contents(self):
        service = SOURCE.parents[2] / 'services/imagen_service.py'
        tree = ast.parse(service.read_text())
        node = next(n for n in tree.body if isinstance(n, ast.AsyncFunctionDef) and n.name == 'generate_image')
        captured = []
        def provider(**kwargs):
            captured.append(kwargs['contents'])
            part = types.SimpleNamespace(inline_data=types.SimpleNamespace(data=b'fake', mime_type='image/png'))
            return types.SimpleNamespace(candidates=[types.SimpleNamespace(content=types.SimpleNamespace(parts=[part]))])
        client = types.SimpleNamespace(models=types.SimpleNamespace(generate_content=provider))
        ns = {'asyncio': asyncio, '_get_client': lambda: (client, 'fake-model'), 'GeneratedImage': lambda **kw: types.SimpleNamespace(**kw),
              'genai_types': types.SimpleNamespace(GenerateContentConfig=lambda **kw: kw, ImageConfig=lambda **kw: kw)}
        exec(compile(ast.Module(body=[node], type_ignores=[]), str(service), 'exec'), ns)
        result = asyncio.run(ns['generate_image']('NS versus DNS records'))
        self.assertEqual(result.prompt, captured[0])
        self.assertIn('clean composition', result.prompt)

    def test_auth_denial_prevents_services(self):
        async def run():
            ns = load()
            def denied(*args): raise PermissionError('workspace denied')
            ns['_image_account_id'] = denied
            payload = types.SimpleNamespace(workspace_id=99)
            with self.assertRaises(PermissionError):
                await ns['generate_section_image'](None, payload, None)
            with self.assertRaises(PermissionError):
                await ns['enhance_article_images'](None, payload, None)
        asyncio.run(run())

if __name__ == '__main__': unittest.main()
