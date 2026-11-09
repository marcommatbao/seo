<?php
/**
 * GenSeo Schema — theme functions.php snippet
 * ===========================================
 * For customers who don't want a plugin. Paste EVERYTHING below into your
 * (child) theme's functions.php. Functionally equivalent to the plugin, just
 * condensed. Guarded with function_exists so it won't collide if the plugin is
 * also active.
 */

if (!function_exists('genseo_render_schema_jsonld')) {

    add_action('init', function () {
        $auth = function () { return current_user_can('edit_posts'); };
        $keys = array('_genseo_schema_jsonld', '_genseo_schema_hash', '_genseo_schema_mode',
                      '_genseo_schema_types', '_genseo_schema_plugin_hint',
                      '_genseo_schema_updated_at', '_genseo_schema_source');
        $types = apply_filters('genseo_schema_allowed_post_types', array('post', 'page'));
        foreach ($types as $pt) {
            foreach ($keys as $k) {
                register_post_meta($pt, $k, array(
                    'type' => 'string', 'single' => true,
                    'show_in_rest' => true, 'auth_callback' => $auth,
                ));
            }
        }
    });

    function genseo_detect_seo_plugin() {
        if (defined('RANK_MATH_VERSION') || class_exists('RankMath')) return 'rank_math';
        if (defined('WPSEO_VERSION') || class_exists('WPSEO_Frontend') || class_exists('WPSEO_Options')) return 'yoast';
        return 'none';
    }

    function genseo_extract_schema_types($d) {
        $t = array();
        if (isset($d['@type'])) $t = array_merge($t, (array) $d['@type']);
        if (isset($d['@graph']) && is_array($d['@graph'])) {
            foreach ($d['@graph'] as $n) {
                if (is_array($n) && isset($n['@type'])) $t = array_merge($t, (array) $n['@type']);
            }
        }
        return array_values(array_unique(array_filter($t)));
    }

    function genseo_validate_schema($json) {
        $d = json_decode($json, true);
        if (!is_array($d) || empty($d) || !isset($d['@context'])) return false;
        if (isset($d['@graph']) && is_array($d['@graph'])) $nodes = $d['@graph'];
        elseif (isset($d['@type'])) $nodes = array($d);
        else return false;
        foreach ($nodes as $n) {
            if (!is_array($n)) continue;
            $ty = isset($n['@type']) ? $n['@type'] : '';
            if ($ty === 'FAQPage' && empty($n['mainEntity'])) return false;
            if ($ty === 'HowTo' && empty($n['step'])) return false;
        }
        return $d;
    }

    function genseo_schema_can_render($d, $mode, $hint, $post_id) {
        if ($mode === 'disabled') return false;
        $plugin = ($hint && $hint !== 'auto') ? $hint : genseo_detect_seo_plugin();
        $article = array('Article', 'BlogPosting', 'NewsArticle', 'TechArticle');
        if (in_array($plugin, array('rank_math', 'yoast'), true)
            && in_array($mode, array('auto_safe', 'custom_append_only'), true)) {
            foreach (genseo_extract_schema_types($d) as $t) {
                if (in_array($t, $article, true)) return false;
            }
        }
        return true;
    }

    add_action('wp_head', 'genseo_render_schema_jsonld', 90);
    function genseo_render_schema_jsonld() {
        if (is_admin() || is_feed() || is_preview() || is_404() || is_search() || !is_singular()) return;
        $post_id = get_queried_object_id();
        if (!$post_id) return;
        $allowed = apply_filters('genseo_schema_allowed_post_types', array('post', 'page'));
        if (!in_array(get_post_type($post_id), $allowed, true)) return;

        $json = get_post_meta($post_id, '_genseo_schema_jsonld', true);
        $mode = get_post_meta($post_id, '_genseo_schema_mode', true);
        $hint = get_post_meta($post_id, '_genseo_schema_plugin_hint', true);
        if (empty($json) || $mode === 'disabled') return;

        $d = genseo_validate_schema($json);
        if ($d === false) return;
        if (!apply_filters('genseo_schema_enabled', true, $post_id, $d)) return;
        $d = apply_filters('genseo_schema_payload', $d, $post_id);
        $can = apply_filters('genseo_schema_can_render', genseo_schema_can_render($d, $mode, $hint, $post_id), $d, $post_id);
        if (!$can) return;

        echo "\n" . '<script type="application/ld+json" class="genseo-schema-jsonld">' . "\n";
        echo wp_json_encode($d, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
        echo "\n" . '</script>' . "\n";
    }
}
