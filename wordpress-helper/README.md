# GenSeo Schema Helper (WordPress)

Renders the JSON-LD schema that **GenSeo AI** publishes (in post meta) into the
page `<head>` — cleanly, once per page, and **without duplicating Rank Math /
Yoast**. The schema is NOT written into the post content.

> Only needed if your workspace uses **`schema_inject_method = "meta"`**. The
> default method (`"content"`) embeds the JSON-LD `<script>` directly in the post
> body and needs **no** plugin — in that case you can ignore this folder.

## 1. Install (pick one)

**A. Must-Use plugin (recommended — always on, can't be deactivated):**
```
cp genseo-schema-helper.php  wp-content/mu-plugins/
```
(Create `wp-content/mu-plugins/` if it doesn't exist. mu-plugins auto-load — no activation.)

**B. Normal plugin:**
```
cp genseo-schema-helper.php  wp-content/plugins/
```
Then Plugins → activate **GenSeo Schema Helper**.

**C. No plugin — paste into theme:** copy the contents of
`theme-functions-snippet.php` into your **child theme**'s `functions.php`.

*(The same `genseo-schema-helper.php` works in both `plugins/` and `mu-plugins/`.)*

## 2. Post meta contract (written by the GenSeo AI WordPress Publisher)

| Meta key | Meaning |
|---|---|
| `_genseo_schema_jsonld` | Final JSON-LD payload (the `@graph`). **Required** — no key, no output. |
| `_genseo_schema_mode` | `disabled` \| `auto_safe` \| `custom_append_only` \| `custom_override` |
| `_genseo_schema_plugin_hint` | `rank_math` \| `yoast` \| `none` \| `auto` (GenSeo's view; the helper still self-detects) |
| `_genseo_schema_types` | JSON array of final types, e.g. `["FAQPage"]` (debug) |
| `_genseo_schema_hash` | Hash of the payload (debug / idempotency) |
| `_genseo_schema_updated_at` | ISO-8601 timestamp |
| `_genseo_schema_source` | `genseo-ai` |

The helper **registers these meta keys for the REST API** (`show_in_rest` +
`auth_callback = current_user_can('edit_posts')`). This is required — protected
(`_`-prefixed) meta is otherwise NOT writable via REST, so the publisher's write
would be silently dropped. **No helper installed ⇒ meta can't be saved AND
nothing renders.**

## 3. How it behaves with Rank Math / Yoast

The helper detects the SEO plugin **on the server** (`RANK_MATH_VERSION`,
`WPSEO_VERSION`, etc. — 100% reliable, unlike remote detection):

- **Rank Math / Yoast active + mode `auto_safe` or `custom_append_only`** → the
  helper renders FAQPage / HowTo but **suppresses** any `Article`/`BlogPosting`
  block (the plugin already emits that one → no duplicate). GenSeo's publisher
  also avoids sending Article in these modes, so this is double protection.
- **No SEO plugin** → renders the full graph (incl. BlogPosting).
- **`custom_override`** → renders everything as-is (⚠️ may duplicate the plugin's
  Article — use only if you know what you're doing).
- **`disabled`** → renders nothing.

## 4. Recommended mode

`auto_safe` for almost every site. It's the safest when Rank Math / Yoast is
present and still adds FAQ/HowTo rich-result eligibility.

## 5. Test

1. Open a published post → **View Source** → search `genseo-schema-jsonld`. There
   must be exactly **one** `<script type="application/ld+json" class="genseo-schema-jsonld">` in `<head>`.
2. Re-publish the same post several times → still exactly **one** block (the helper
   reads current meta each load — naturally idempotent).
3. Paste the JSON into the [Schema Markup Validator](https://validator.schema.org/)
   and Google [Rich Results Test](https://search.google.com/test/rich-results).
4. With `WP_DEBUG` on, the helper prints `<!-- GenSeo schema rendered: ... -->` /
   `<!-- GenSeo schema skipped: ... -->` comments to explain its decision.

## 6. Developer filters

```php
// Disable for a specific post / condition.
add_filter('genseo_schema_enabled', fn($on, $post_id, $schema) => $on, 10, 3);
// Mutate the payload before render.
add_filter('genseo_schema_payload', fn($schema, $post_id) => $schema, 10, 2);
// Override the duplicate-avoidance decision.
add_filter('genseo_schema_can_render', fn($can, $schema, $post_id) => $can, 10, 3);
// Add/restrict post types (default: post, page).
add_filter('genseo_schema_allowed_post_types', fn($types) => array_merge($types, ['product']));
```

## 7. Warning

Do **not** use `custom_override` on a site running Rank Math / Yoast unless you
fully understand schema duplication — you can end up with two `Article` blocks,
which Google may flag.
