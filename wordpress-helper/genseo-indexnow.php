<?php
/**
 * Plugin Name: GenSeo IndexNow Key
 * Description: Phục vụ tệp khoá IndexNow (/<khoá>.txt) cho GenSeo AI — để Bing/Yandex nhận thông báo URL mới của website. Khoá do GenSeo đặt qua REST (cần quyền quản trị).
 * Version: 1.0.0
 * Author: GenSeo AI
 *
 * Cài: chép vào wp-content/mu-plugins/ (tự bật) hoặc wp-content/plugins/ rồi kích hoạt.
 */
if (!defined('ABSPATH')) { exit; }

const GENSEO_INDEXNOW_OPTION = 'genseo_indexnow_key';

// GenSeo đặt khoá: POST /wp-json/genseo/v1/indexnow-key {"key": "<32 ký tự hex>"} — chỉ quản trị viên.
add_action('rest_api_init', function () {
    register_rest_route('genseo/v1', '/indexnow-key', [
        'methods'  => 'POST',
        'permission_callback' => function () { return current_user_can('manage_options'); },
        'callback' => function (WP_REST_Request $req) {
            $key = (string) $req->get_param('key');
            if (!preg_match('/^[a-zA-Z0-9-]{8,128}$/D', $key)) {   // D: không nhận xuống dòng cuối
                return new WP_Error('invalid_key', 'Khoá IndexNow không hợp lệ', ['status' => 400]);
            }
            update_option(GENSEO_INDEXNOW_OPTION, $key, false);
            return ['ok' => true, 'key_location' => home_url('/' . $key . '.txt')];
        },
    ]);
});

// Phục vụ /<khoá>.txt — chỉ đúng khoá đã đặt, nội dung là chính khoá (chuẩn IndexNow).
add_action('init', function () {
    $key = get_option(GENSEO_INDEXNOW_OPTION);
    if (!$key) { return; }
    $path = rawurldecode((string) wp_parse_url($_SERVER['REQUEST_URI'] ?? '', PHP_URL_PATH));
    // WordPress cài trong thư mục con (vd /blog/) → tệp khoá ở /blog/<khoá>.txt
    $home = rtrim((string) wp_parse_url(home_url('/'), PHP_URL_PATH), '/');
    if ($path === $home . '/' . $key . '.txt') {
        header('Content-Type: text/plain; charset=utf-8');
        header('X-Robots-Tag: noindex');
        echo $key;
        exit;
    }
}, 0);
