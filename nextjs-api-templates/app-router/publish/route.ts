/**
 * GenSeo AI — Next.js App Router: Nhận bài viết từ GenSeo
 * ==========================================================
 * File này đặt tại: app/api/genseo/publish/route.ts
 * (Dùng cho Next.js 13+ với App Router)
 *
 * ⚠️ CẦN CHỈNH SỬA:
 *   1. Thay tên bảng và cột theo schema MySQL của bạn
 *   2. npm install mysql2 @types/node
 *   3. Thêm vào .env.local:
 *      GENSEO_API_KEY=your-secret-key-here
 *      DATABASE_URL=mysql://user:password@host:3306/dbname
 *      NEXT_PUBLIC_SITE_URL=https://your-domain.vn
 */

import { NextRequest, NextResponse } from 'next/server'
import mysql from 'mysql2/promise'

const API_KEY = process.env.GENSEO_API_KEY!

export async function POST(req: NextRequest) {
  // Xác thực API Key
  const key = req.headers.get('x-api-key')
  if (!key || key !== API_KEY) {
    return NextResponse.json({ error: 'Invalid API key' }, { status: 401 })
  }

  let body: Record<string, unknown>
  try {
    body = await req.json()
  } catch {
    return NextResponse.json({ error: 'Invalid JSON body' }, { status: 400 })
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
  } = body as {
    title: string
    content_html: string
    slug: string
    meta_title?: string
    meta_description?: string
    focus_keyword?: string
    featured_image_url?: string
    categories?: string[]
    tags?: string[]
    status?: string
    author?: string
  }

  if (!title || !content_html || !slug) {
    return NextResponse.json(
      { error: 'Thiếu title, content_html, hoặc slug' },
      { status: 400 }
    )
  }

  let conn: mysql.Connection | null = null
  try {
    conn = await mysql.createConnection(process.env.DATABASE_URL!)

    // ─────────────────────────────────────────────────────────────────
    // ⚠️ THAY ĐỔI PHẦN NÀY THEO SCHEMA CỦA BẠN
    // ─────────────────────────────────────────────────────────────────
    const dbStatus = status === 'publish' ? 'published' : 'draft'

    const [result] = await conn.execute(
      `INSERT INTO posts
         (title, content, slug, meta_title, meta_description,
          focus_keyword, featured_image, status, created_at, updated_at)
       VALUES (?, ?, ?, ?, ?, ?, ?, ?, NOW(), NOW())
       ON DUPLICATE KEY UPDATE
         content          = VALUES(content),
         meta_title       = VALUES(meta_title),
         meta_description = VALUES(meta_description),
         featured_image   = VALUES(featured_image),
         status           = VALUES(status),
         updated_at       = NOW()`,
      [
        title,
        content_html,
        slug,
        meta_title ?? null,
        meta_description ?? null,
        focus_keyword ?? null,
        featured_image_url ?? null,
        dbStatus,
      ]
    ) as mysql.ResultSetHeader[]
    // ─────────────────────────────────────────────────────────────────

    const postId = (result as mysql.ResultSetHeader).insertId
    const postUrl = `${process.env.NEXT_PUBLIC_SITE_URL}/${slug}`

    return NextResponse.json({
      success: true,
      post_id: postId,
      post_url: postUrl,
      published_at: new Date().toISOString(),
    })

  } catch (error) {
    console.error('[GenSeo] Publish error:', error)
    return NextResponse.json(
      { error: (error as Error).message || 'Database error' },
      { status: 500 }
    )
  } finally {
    if (conn) await conn.end()
  }
}
