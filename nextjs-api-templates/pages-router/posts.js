/**
 * GenSeo AI — Next.js Pages Router: Kéo danh sách bài viết (Pull)
 * =================================================================
 * File này đặt tại: pages/api/genseo/posts.js
 *
 * Trả về đầy đủ để GenSeo có thể:
 *   - Xem danh sách bài published / draft
 *   - Kéo content_html về để AI rewrite
 *   - Xem SEO meta (meta_title, meta_description, focus_keyword)
 *   - Xem views, categories, tags
 *
 * ⚠️ CẦN CHỈNH SỬA: Thay tên bảng và cột theo schema của bạn
 */

import mysql from 'mysql2/promise'

const API_KEY = process.env.GENSEO_API_KEY

export default async function handler(req, res) {
  if (req.method !== 'GET') {
    return res.status(405).json({ error: 'Method not allowed' })
  }

  const key = req.headers['x-api-key']
  if (!key || key !== API_KEY) {
    return res.status(401).json({ error: 'Invalid API key' })
  }

  const page  = Math.max(1, parseInt(req.query.page)  || 1)
  const limit = Math.min(100, parseInt(req.query.limit) || 50)
  const offset = (page - 1) * limit

  let conn
  try {
    conn = await mysql.createConnection(process.env.DATABASE_URL)

    // ─────────────────────────────────────────────────────────────────
    // ⚠️ THAY ĐỔI PHẦN NÀY THEO SCHEMA CỦA BẠN
    //
    // Các cột thường gặp và tên thay thế:
    //   content_html  → có thể là: content, body, post_content, html_content
    //   meta_title    → có thể là: seo_title, og_title
    //   meta_desc     → có thể là: seo_description, og_description, excerpt
    //   focus_keyword → có thể là: keyword, primary_keyword, focus_kw
    //   featured_image→ có thể là: thumbnail, cover_image, image_url
    //   view_count    → có thể là: views, hit_count, page_views
    //   created_at    → có thể là: published_at, post_date, date_created
    // ─────────────────────────────────────────────────────────────────
    const [[{ total }]] = await conn.execute(
      'SELECT COUNT(*) AS total FROM posts'
    )

    const [rows] = await conn.execute(
      `SELECT
         id,
         title,
         slug,
         status,
         content         AS content_html,
         meta_title,
         meta_description,
         focus_keyword,
         featured_image  AS featured_image_url,
         view_count      AS views,
         created_at      AS published_at,
         updated_at
       FROM posts
       ORDER BY created_at DESC
       LIMIT ? OFFSET ?`,
      [limit, offset]
    )
    // ─────────────────────────────────────────────────────────────────

    // ── Categories & Tags ─────────────────────────────────────────────
    // Nếu site lưu categories/tags trong bảng riêng, uncomment và chỉnh:
    //
    // const postIds = rows.map(r => r.id)
    // const [cats] = await conn.execute(
    //   `SELECT pc.post_id, c.name
    //    FROM post_categories pc JOIN categories c ON c.id = pc.category_id
    //    WHERE pc.post_id IN (?)`, [postIds]
    // )
    // const [tagRows] = await conn.execute(
    //   `SELECT pt.post_id, t.name
    //    FROM post_tags pt JOIN tags t ON t.id = pt.tag_id
    //    WHERE pt.post_id IN (?)`, [postIds]
    // )
    // const catMap = cats.reduce((acc, c) => { (acc[c.post_id] ??= []).push(c.name); return acc }, {})
    // const tagMap = tagRows.reduce((acc, t) => { (acc[t.post_id] ??= []).push(t.name); return acc }, {})
    // ─────────────────────────────────────────────────────────────────

    const siteUrl = process.env.NEXT_PUBLIC_SITE_URL || ''
    return res.status(200).json({
      total,
      posts: rows.map(p => ({
        id:                p.id,
        title:             p.title,
        slug:              p.slug,
        status:            p.status,
        published_at:      p.published_at,
        updated_at:        p.updated_at,
        url:               `${siteUrl}/${p.slug}`,
        views:             p.views || 0,
        content_html:      p.content_html || '',
        meta_title:        p.meta_title        || null,
        meta_description:  p.meta_description  || null,
        focus_keyword:     p.focus_keyword      || null,
        featured_image_url: p.featured_image_url || null,
        // categories:     catMap[p.id] || [],  // uncomment nếu dùng bảng riêng
        // tags:           tagMap[p.id] || [],  // uncomment nếu dùng bảng riêng
        categories:        [],
        tags:              [],
      })),
    })

  } catch (error) {
    console.error('[GenSeo] Pull posts error:', error)
    return res.status(500).json({ error: error.message || 'Database error' })
  } finally {
    if (conn) await conn.end()
  }
}
