# WordPress Schema Meta Contract

How GenSeo AI syncs JSON-LD schema to WordPress when a workspace uses
**`schema_inject_method = "meta"`**. (The default `"content"` embeds the
`<script>` in the post body and needs none of this.)

## 1. Post meta keys GenSeo AI writes

Written on publish via the WP REST API `meta` field (built by
`schema_generator_service.build_schema_meta`).

| Meta key | Type | Example |
|---|---|---|
| `_genseo_schema_jsonld` | string (minified JSON-LD) | `{"@context":"https://schema.org","@graph":[…]}` |
| `_genseo_schema_mode` | string | `auto_safe` \| `custom_append_only` \| `custom_override` \| `disabled` |
| `_genseo_schema_plugin_hint` | string | `rank_math` \| `yoast` \| `none` |
| `_genseo_schema_hash` | string | first 16 hex of sha256(jsonld) — change detection |
| `_genseo_schema_types` | string (JSON array) | `["FAQPage","HowTo"]` |
| `_genseo_schema_updated_at` | string (ISO-8601) | `2026-06-03T09:00:00+00:00` |
| `_genseo_schema_source` | string | `genseo-ai` |

`_genseo_schema_jsonld` is the only required key — if it's absent the helper
outputs nothing.

## 2. The WordPress side MUST register these keys for REST

WordPress **silently drops** writes to protected (`_`-prefixed) meta over REST
unless the keys are registered with `show_in_rest => true` + an `auth_callback`.
The bundled **GenSeo Schema Helper** (`wordpress-helper/`) does this:

```php
register_post_meta('post', '_genseo_schema_jsonld', array(
    'type'          => 'string',
    'single'        => true,
    'show_in_rest'  => true,
    'auth_callback' => function () { return current_user_can('edit_posts'); },
));
// …same for the other _genseo_schema_* keys, for each allowed post type.
```

**No helper installed ⇒ the meta write is dropped AND nothing renders.**

## 3. How GenSeo verifies the sync (no silent failure)

The WP create-post response echoes back **registered** meta. After publishing,
the publisher checks the response:

- `_genseo_schema_jsonld` present in the returned `meta` → `schema_meta_sync = "success"`.
- absent → `schema_meta_sync = "warning"` (helper not installed / keys not registered).
- content method / schema disabled → `schema_meta_sync = ""` (n/a).

This is stored on `articles.schema_meta_sync` and surfaced in the publish UI
(✅ synced / ⚠️ "cài GenSeo Schema Helper").

## 4. How the helper renders (and avoids duplicating Rank Math / Yoast)

At `wp_head` (priority 90) the helper reads the meta and prints ONE
`<script type="application/ld+json" class="genseo-schema-jsonld">`. The
`_genseo_schema_mode` + server-side plugin detection decide what renders:

| Mode | Rank Math / Yoast active | No SEO plugin |
|---|---|---|
| `disabled` | render nothing | render nothing |
| `auto_safe` | render FAQ/HowTo, **suppress** Article/BlogPosting (plugin owns it) | render full graph |
| `custom_append_only` | render FAQ/HowTo only | render FAQ/HowTo only |
| `custom_override` | render everything (⚠️ may duplicate plugin's Article) | render everything |

`_genseo_schema_plugin_hint` lets GenSeo tell the helper which plugin it assumed;
the helper still self-detects (`RANK_MATH_VERSION` / `WPSEO_VERSION`) and prefers
the reliable server-side detection. **Two layers of de-dup:** GenSeo doesn't even
*send* an Article block in `auto_safe`/`append_only` on a plugin site, and the
helper also suppresses it.

## 5. Idempotency

The helper renders from current meta on every page load → always exactly one
block, no append-on-update problem. `_genseo_schema_hash` is for debugging /
future skip-if-unchanged optimization.

## 6. Deploy checklist

1. Deploy GenSeo AI backend (writes meta when `schema_inject_method="meta"`).
2. Install `wordpress-helper/genseo-schema-helper.php` into the WP site's
   `wp-content/mu-plugins/` (or paste `theme-functions-snippet.php`).
3. Set the workspace to `schema_inject_method = "meta"` (Content Engine → 📄
   Schema → ⚙️ Mặc định cho workspace).
4. Publish a draft → publish UI should show **✅ Schema synced** (a ⚠️ warning
   means the helper isn't installed/registered).
5. Verify `GET /wp-json/wp/v2/posts/{id}?_fields=meta` contains
   `_genseo_schema_jsonld`.
6. View-source the article → one `genseo-schema-jsonld` `<script>` in `<head>`.
7. Test with Rank Math / Yoast active → confirm no duplicate Article block.
