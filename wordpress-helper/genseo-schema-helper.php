<?php
/**
 * Plugin Name: GenSeo Schema Helper
 * Description: Renders JSON-LD schema published by GenSeo AI (post meta _genseo_schema_jsonld) into <head>, idempotently, without duplicating Rank Math / Yoast.
 * Version:     1.0.0
 * Author:      Mắt Bão — GenSeo AI
 * License:     GPL-2.0+
 *
 * Drop this file into either:
 *   - wp-content/mu-plugins/genseo-schema-helper.php   (auto-loaded, recommended)
 *   - wp-content/plugins/genseo-schema-helper.php       (then activate)
 * Or paste theme-functions-snippet.php into your (child) theme functions.php.
 *
 * It reads schema GenSeo AI writes to post meta and prints ONE <script
 * type="application/ld+json"> at wp_head. It never writes to post_content.
 */

if (!defined('ABSPATH')) {
    exit; // no direct access
}

/* ── Post-meta contract written by the GenSeo AI WordPress Publisher ──────── */
if (!defined('GENSEO_META_JSONLD'))      define('GENSEO_META_JSONLD', '_genseo_schema_jsonld');
if (!defined('GENSEO_META_HASH'))        define('GENSEO_META_HASH', '_genseo_schema_hash');
if (!defined('GENSEO_META_MODE'))        define('GENSEO_META_MODE', '_genseo_schema_mode');
if (!defined('GENSEO_META_TYPES'))       define('GENSEO_META_TYPES', '_genseo_schema_types');
if (!defined('GENSEO_META_PLUGIN_HINT')) define('GENSEO_META_PLUGIN_HINT', '_genseo_schema_plugin_hint');
if (!defined('GENSEO_META_UPDATED_AT'))  define('GENSEO_META_UPDATED_AT', '_genseo_schema_updated_at');
if (!defined('GENSEO_META_SOURCE'))      define('GENSEO_META_SOURCE', '_genseo_schema_source');

/**
 * Register the meta keys for REST so the GenSeo publisher (authenticated via
 * Application Password) can write them. Protected ('_'-prefixed) keys are NOT
 * writable via REST unless registered with show_in_rest + an auth_callback.
 * WITHOUT this registration the publisher's meta write is silently dropped.
 */
add_action('init', 'genseo_register_schema_meta');
function genseo_register_schema_meta() {
    $auth = function () { return current_user_can('edit_posts'); };
    $keys = array(
        GENSEO_META_JSONLD, GENSEO_META_HASH, GENSEO_META_MODE,
        GENSEO_META_TYPES, GENSEO_META_PLUGIN_HINT, GENSEO_META_UPDATED_AT,
        GENSEO_META_SOURCE,
    );
    foreach (genseo_allowed_post_types() as $pt) {
        foreach ($keys as $key) {
            register_post_meta($pt, $key, array(
                'type'          => 'string',
                'single'        => true,
                'show_in_rest'  => true,
                'auth_callback' => $auth,
            ));
        }
    }
}

/* ── Render at wp_head ────────────────────────────────────────────────────── */
add_action('wp_head', 'genseo_render_schema_jsonld', 90);
function genseo_render_schema_jsonld() {
    if (is_admin() || is_feed() || is_preview() || is_404() || is_search()) {
        return;
    }
    if (!is_singular()) {
        return;
    }

    $post_id = get_queried_object_id();
    if (!$post_id) {
        return;
    }

    $post_type = get_post_type($post_id);
    if (!in_array($post_type, genseo_allowed_post_types(), true)) {
        genseo_debug_comment('skipped: post type ' . $post_type . ' not allowed');
        return;
    }

    $schema_json = get_post_meta($post_id, GENSEO_META_JSONLD, true);
    $schema_mode = get_post_meta($post_id, GENSEO_META_MODE, true);
    $plugin_hint = get_post_meta($post_id, GENSEO_META_PLUGIN_HINT, true);

    if (empty($schema_json)) {
        return; // no schema written → output nothing
    }
    if ($schema_mode === 'disabled') {
        genseo_debug_comment('skipped: schema_mode disabled');
        return;
    }

    $decoded = genseo_validate_schema($schema_json);
    if ($decoded === false) {
        genseo_debug_comment('skipped: invalid schema payload');
        return;
    }

    // dev filter: allow disabling per post
    if (!apply_filters('genseo_schema_enabled', true, $post_id, $decoded)) {
        genseo_debug_comment('skipped: disabled via filter');
        return;
    }
    // dev filter: allow mutating the payload
    $decoded = apply_filters('genseo_schema_payload', $decoded, $post_id);

    $can_render = genseo_schema_can_render($decoded, $schema_mode, $plugin_hint, $post_id);
    $can_render = apply_filters('genseo_schema_can_render', $can_render, $decoded, $post_id);
    if (!$can_render) {
        genseo_debug_comment('skipped: Rank Math/Yoast conflict (mode ' . $schema_mode . ')');
        return;
    }

    $types = genseo_extract_schema_types($decoded);
    genseo_debug_comment('rendered: ' . implode(', ', $types));

    echo "\n" . '<script type="application/ld+json" class="genseo-schema-jsonld">' . "\n";
    echo wp_json_encode($decoded, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
    echo "\n" . '</script>' . "\n";
}

/* ── SEO plugin detection (server-side = reliable) ────────────────────────── */
function genseo_detect_seo_plugin() {
    if (defined('RANK_MATH_VERSION') || class_exists('RankMath')) {
        return 'rank_math';
    }
    if (defined('WPSEO_VERSION') || class_exists('WPSEO_Frontend') || class_exists('WPSEO_Options')) {
        return 'yoast';
    }
    return 'none';
}

/* ── Duplicate-avoidance ──────────────────────────────────────────────────── */
function genseo_schema_can_render($decoded, $schema_mode, $plugin_hint, $post_id) {
    if ($schema_mode === 'disabled') {
        return false;
    }
    // Prefer the hint GenSeo AI sent; else detect on the site.
    $plugin = ($plugin_hint && $plugin_hint !== 'auto')
        ? $plugin_hint
        : genseo_detect_seo_plugin();

    $types   = genseo_extract_schema_types($decoded);
    $article = array('Article', 'BlogPosting', 'NewsArticle', 'TechArticle');

    // On a Rank Math / Yoast site, never re-render the Article/BlogPosting block
    // in the safe modes (the plugin already emits it).
    if (in_array($plugin, array('rank_math', 'yoast'), true)
        && in_array($schema_mode, array('auto_safe', 'custom_append_only'), true)) {
        foreach ($types as $t) {
            if (in_array($t, $article, true)) {
                return false;
            }
        }
        return true;
    }

    // custom_override (or no SEO plugin) → render everything as-is.
    return true;
}

/* ── Type extraction ──────────────────────────────────────────────────────── */
function genseo_extract_schema_types($decoded) {
    $types = array();
    if (isset($decoded['@type'])) {
        if (is_array($decoded['@type'])) {
            $types = array_merge($types, $decoded['@type']);
        } else {
            $types[] = $decoded['@type'];
        }
    }
    if (isset($decoded['@graph']) && is_array($decoded['@graph'])) {
        foreach ($decoded['@graph'] as $node) {
            if (is_array($node) && isset($node['@type'])) {
                if (is_array($node['@type'])) {
                    $types = array_merge($types, $node['@type']);
                } else {
                    $types[] = $node['@type'];
                }
            }
        }
    }
    return array_values(array_unique(array_filter($types)));
}

/* ── Validation: returns decoded array or false ───────────────────────────── */
function genseo_validate_schema($schema_json) {
    $decoded = json_decode($schema_json, true);
    if (!is_array($decoded) || empty($decoded)) {
        return false;
    }
    if (!isset($decoded['@context'])) {
        return false;
    }
    $nodes = array();
    if (isset($decoded['@graph']) && is_array($decoded['@graph'])) {
        $nodes = $decoded['@graph'];
    } elseif (isset($decoded['@type'])) {
        $nodes = array($decoded);
    } else {
        return false; // neither @graph nor @type
    }
    foreach ($nodes as $node) {
        if (!is_array($node)) {
            continue;
        }
        $t = isset($node['@type']) ? $node['@type'] : '';
        if ($t === 'FAQPage' && empty($node['mainEntity'])) {
            return false;
        }
        if ($t === 'HowTo' && empty($node['step'])) {
            return false;
        }
    }
    return $decoded;
}

/* ── Allowed post types (filterable) ──────────────────────────────────────── */
function genseo_allowed_post_types() {
    $allowed = array('post', 'page');
    return apply_filters('genseo_schema_allowed_post_types', $allowed);
}

/* ── Debug comment (only when WP_DEBUG) ───────────────────────────────────── */
function genseo_debug_comment($msg) {
    if (defined('WP_DEBUG') && WP_DEBUG) {
        echo "\n" . '<!-- GenSeo schema ' . esc_html($msg) . ' -->' . "\n";
    }
}
