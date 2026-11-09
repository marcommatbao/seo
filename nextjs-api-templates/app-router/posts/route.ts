/**
 * GenSeo AI — Next.js App Router: Kéo danh sách bài viết (Pull)
 * ================================================================
 * File này đặt tại: app/api/genseo/posts/route.ts
 * (Dùng cho Next.js 13+ với App Router)
 *
 * Trả về đầy đủ để GenSeo có thể:
 *   - Xem danh sách bài published / draft
 *   - Kéo content_html về để AI rewrite
 *   - Xem SEO meta (meta_title, meta_description, focus_keyword)
 *   - Xem views, categories, tags
 *
 * ⚠️ CẦN CHỈNH SỬA: Thay tên bảng và cột theo schema của bạn
 */

import { NextRequest, NextResponse } from 'next/server'
import mysql from 'mysql2/promise'

const API_KEY = process.env.GENSEO_API_KEY!

export async function GET(req: NextRequest) {
  const key = req.headers.get('x-api-key')
  if (!key || key !== API_KEY) {
    return NextResponse.json({ error: 'Invalid API key' }, { status: 401 })
  }

  const { searchParams } = new URL(req.url)
  const page  = Math.max(1, parseInt(searchParams.get('page')  || '1'))
  const limit = Math.min(100, parseInt(searchParams.get('limit') || '50'))
  const offset = (page - 1) * limit

  let conn: mysql.Connection | null = null
  try {
    conn = await mysql.createConnection(process.env.DATABASE_URL!)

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
    const [[countRow]] = await conn.execute(
      'SELECT COUNT(*) AS total FROM posts'
    ) as [Array<{ total: number }>, mysql.FieldPacket[]]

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
    ) as [Array<Record<string, unknown>>, mysql.FieldPacket[]]
    // ─────────────────────────────────────────────────────────────────

    // ── Categories & Tags ─────────────────────────────────────────────
    // Nếu site lưu categories/tags trong bảng riêng, uncomment và chỉnh:
    //
    // const postIds = rows.map(r => r.id)
    // const [cats] = await conn.execute(
    //   `SELECT pc.post_id, c.name
    //    FROM post_categories pc JOIN categories c ON c.id = pc.category_id
    //    WHERE pc.post_id IN (?)`, [postIds]
    // ) as [Array<{post_id:number; name:string}>, mysql.FieldPacket[]]
    //
    // const [tagRows] = await conn.execute(
    //   `SELECT pt.post_id, t.name
    //    FROM post_tags pt JOIN tags t ON t.id = pt.tag_id
    //    WHERE pt.post_id IN (?)`, [postIds]
    // ) as [Array<{post_id:number; name:string}>, mysql.FieldPacket[]]
    //
    // const catMap  = cats.reduce((acc, c) => { (acc[c.post_id] ??= []).push(c.name); return acc }, {} as Record<number,string[]>)
    // const tagMap  = tagRows.reduce((acc, t) => { (acc[t.post_id] ??= []).push(t.name); return acc }, {} as Record<number,string[]>)
    // ─────────────────────────────────────────────────────────────────

    const siteUrl = process.env.NEXT_PUBLIC_SITE_URL || ''
    return NextResponse.json({
      total: countRow.total,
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
        meta_title:        p.meta_title    || null,
        meta_description:  p.meta_description || null,
        focus_keyword:     p.focus_keyword  || null,
        featured_image_url: p.featured_image_url || null,
        // categories:     catMap[p.id as number]  || [],  // uncomment nếu dùng bảng riêng
        // tags:           tagMap[p.id as number]   || [],  // uncomment nếu dùng bảng riêng
        categories:        [],
        tags:              [],
      })),
    })

  } catch (error) {
    console.error('[GenSeo] Pull posts error:', error)
    return NextResponse.json(
      { error: (error as Error).message || 'Database error' },
      { status: 500 }
    )
  } finally {
    if (conn) await conn.end()
  }
}
