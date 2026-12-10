/** Only visible paragraph text; never attrs, image alt, HTML or evidence metadata. */
export function sanitizeImageText(text: string, limit = 2000): string {
  return text.replace(/<script\b[^>]*>[\s\S]*?<\/script>/gi, ' ')
    .replace(/<[^>]*>/g, ' ').replace(/[\u0000-\u0009\u000b-\u001f\u007f]/g, ' ')
    .replace(/https?:\/\/\S+|[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}|\b(?:\d{1,3}\.){3}\d{1,3}\b|(?<!\w)\+?\d[\d ()-]{8,}\d/g, '[redacted]')
    .replace(/\b(?:api[_ -]?key|password|token|secret)\s*[:=]\s*\S+/gi, '[redacted]')
    .trim().slice(0, limit);
}
export function imageSections(doc: any) {
  const blocks: {type: string; text: string; level: number; pos: number; hidden: boolean}[] = [];
  doc.descendants((node: any, pos: number) => {
    if (node.attrs?.hidden || node.attrs?.['aria-hidden'] || node.type.name.toLowerCase().includes('evidence')) return false;
    if (node.type.name === 'heading' || node.type.name === 'paragraph') {
      blocks.push({type: node.type.name, text: node.textContent, level: node.attrs.level || 0, pos, hidden: false});
      return false;
    }
  });
  return blocks.filter(b => b.type === 'heading').map((heading, index) => {
    const start = blocks.indexOf(heading);
    const paragraphs: string[] = [];
    for (const block of blocks.slice(start + 1)) {
      if (block.type === 'heading' && block.level <= heading.level) break;
      if (block.type === 'paragraph' && !/^\s*\[(?:IMG:|Ảnh chưa tải được:|Gợi ý:)/i.test(block.text)) paragraphs.push(block.text);
    }
    return {index, text: heading.text, level: heading.level, pos: heading.pos,
      context: sanitizeImageText(paragraphs.join('\n'))};
  });
}
