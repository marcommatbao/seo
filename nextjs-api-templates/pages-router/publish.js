/**
 * GenSeo AI — Next.js API: Nhận bài viết từ GenSeo
 * ===================================================
 * File này đặt tại: pages/api/genseo/publish.js
 *
 * ⚠️ CẦN CHỈNH SỬA:
 *   1. Thay tên bảng và tên cột theo đúng schema MySQL của site bạn
 *   2. Cài package: npm install mysql2
 *   3. Thêm vào .env.local:
 *      GENSEO_API_KEY=your-secret-key-here
 *      DATABASE_URL=mysql://user:password@host:3306/dbname
 *      NEXT_PUBLIC_SITE_URL=https://your-domain.vn
 */

import mysql from 'mysql2/promise'

const API_KEY = process.env.GENSEO_API_KEY

export default async function handler(req, res) {
  // Chỉ chấp nhận POST
  if (req.method !== 'POST') {
    return res.status(405).json({ error: 'Method not allowed' })
  }

  // Xác thực API Key
  const key = req.headers['x-api-key']
  if (!key || key !== API_KEY) {
    return res.status(401).json({ error: 'Invalid API key' })
  }

  const {
    title,
    content_html,
    slug,
    meta_title,
    meta_description,
    focus_keyword,
    featured_image_url,
    categories,
    tags,
    status,
    author,
  } = req.body

  // Validate bắt buộc
  if (!title || !content_html || !slug) {
    return res.status(400).json({ error: 'Thiếu title, content_html, hoặc slug' })
  }

  let conn
  try {
    conn = await mysql.createConnection(process.env.DATABASE_URL)

    // ─────────────────────────────────────────────────────────────────
    // ⚠️ THAY ĐỔI PHẦN NÀY THEO SCHEMA CỦA BẠN
    // ─────────────────────────────────────────────────────────────────
    //
    // Ví dụ nếu bảng của bạn tên là "articles" với cột "body" thay vì "content":
    //   INSERT INTO articles (title, body, slug, ...) VALUES (...)
    //
    // Ví dụ nếu status dùng 0/1 thay vì 'published'/'draft':
    //   const dbStatus = status === 'publish' ? 1 : 0
    //
    const dbStatus = status === 'publish' ? 'published' : 'draft'

    const [result] = await conn.execute(
      `INSERT INTO posts
         (title, content, slug, meta_title, meta_description,
          focus_keyword, featured_image, status, created_at, updated_at)
       VALUES (?, ?, ?, ?, ?, ?, ?, ?, NOW(), NOW())
       ON DUPLICATE KEY UPDATE
         content      = VALUES(content),
         meta_title   = VALUES(meta_title),
         meta_description = VALUES(meta_description),
         featured_image = VALUES(featured_image),
         status       = VALUES(status),
         updated_at   = NOW()`,
      [
        title,
        content_html,
        slug,
        meta_title || null,
        meta_description || null,
        focus_keyword || null,
        featured_image_url || null,
        dbStatus,
      ]
    )
    // ─────────────────────────────────────────────────────────────────

    const postId = result.insertId || result.info?.match?.(/changed: (\d+)/)?.[1]
    const postUrl = `${process.env.NEXT_PUBLIC_SITE_URL}/${slug}`

    return res.status(200).json({
      success: true,
      post_id: postId,
      post_url: postUrl,
      published_at: new Date().toISOString(),
    })

  } catch (error) {
    console.error('[GenSeo] Publish error:', error)
    return res.status(500).json({ error: error.message || 'Database error' })
  } finally {
    if (conn) await conn.end()
  }
}
