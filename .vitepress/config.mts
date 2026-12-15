import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { defineConfig, type DefaultTheme } from 'vitepress'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const ROOT_DIR = path.resolve(__dirname, '..')
const COMPANIES_DIR = path.join(ROOT_DIR, '公司')
const GITHUB_REPO = 'https://github.com/andywu1998/investment-research'

interface CompanyMeta {
  dirName: string
  code?: string
  exchange?: string
}

function readCompanyMeta(dirName: string): CompanyMeta {
  const jsonPath = path.join(COMPANIES_DIR, dirName, '公司.json')
  if (fs.existsSync(jsonPath)) {
    try {
      const data = JSON.parse(fs.readFileSync(jsonPath, 'utf-8'))
      return {
        dirName,
        code: data.code,
        exchange: data.exchange,
      }
    } catch {
      // ignore malformed json
    }
  }
  return { dirName }
}

function formatStockCode(c: CompanyMeta): string {
  if (!c.code) return ''
  const ex = (c.exchange || 'HKEX').toUpperCase()
  const suffixMap: Record<string, string> = {
    SSE: 'SH',
    SH: 'SH',
    SZSE: 'SZ',
    SZ: 'SZ',
    BSE: 'BJ',
    BJ: 'BJ',
    NASDAQ: 'US',
    NYSE: 'US',
    AMEX: 'US',
    US: 'US',
    HKEX: 'HK',
    HK: 'HK',
  }
  const suffix = suffixMap[ex] || 'HK'
  return `${c.code}.${suffix}`
}

function isAShare(c: CompanyMeta): boolean {
  const ex = (c.exchange || 'HKEX').toUpperCase()
  return ['SSE', 'SH', 'SZSE', 'SZ', 'BSE', 'BJ'].includes(ex)
}

function isUSStock(c: CompanyMeta): boolean {
  const ex = (c.exchange || 'HKEX').toUpperCase()
  return ['NASDAQ', 'NYSE', 'AMEX', 'US'].includes(ex)
}

function listCompanies(): CompanyMeta[] {
  if (!fs.existsSync(COMPANIES_DIR)) return []
  return fs
    .readdirSync(COMPANIES_DIR, { withFileTypes: true })
    .filter((d) => d.isDirectory() && !d.name.startsWith('.'))
    .map((d) => readCompanyMeta(d.name))
    .sort((a, b) => a.dirName.localeCompare(b.dirName, 'zh-CN'))
}

function toWebLink(relPath: string): string {
  return '/' + relPath.replace(/\\/g, '/').replace(/\.md$/i, '')
}

function cleanLabel(fileName: string): string {
  const base = fileName.replace(/\.md$/i, '')
  if (base === 'README') return '总览'
  return base
}

function listMdFilesInDir(absDir: string, relBase: string, sortDesc = false): DefaultTheme.SidebarItem[] {
  if (!fs.existsSync(absDir)) return []
  const entries = fs
    .readdirSync(absDir, { withFileTypes: true })
    .filter((e) => e.isFile() && e.name.endsWith('.md'))
    .map((e) => e.name)

  const readme = entries.filter((n) => n === 'README.md')
  const others = entries
    .filter((n) => n !== 'README.md')
    .sort((a, b) => (sortDesc ? b.localeCompare(a, 'zh-CN') : a.localeCompare(b, 'zh-CN')))

  return [...readme, ...others].map((name) => ({
    text: cleanLabel(name),
    link: toWebLink(path.join(relBase, name)),
  }))
}

function listResearchItems(companyDir: string): DefaultTheme.SidebarItem[] {
  const relBase = path.join('公司', companyDir, '研报与专题')
  const absBase = path.join(ROOT_DIR, relBase)
  if (!fs.existsSync(absBase)) return []

  const items: DefaultTheme.SidebarItem[] = []
  if (fs.existsSync(path.join(absBase, 'README.md'))) {
    items.push({ text: '专题总览', link: toWebLink(path.join(relBase, 'README.md')) })
  }

  const rootMdFiles = fs
    .readdirSync(absBase, { withFileTypes: true })
    .filter((f) => f.isFile() && f.name.endsWith('.md') && f.name !== 'README.md')
    .map((f) => f.name)
    .sort((a, b) => b.localeCompare(a, 'zh-CN'))

  for (const fn of rootMdFiles) {
    items.push({ text: cleanLabel(fn), link: toWebLink(path.join(relBase, fn)) })
  }

  const subdirs = fs
    .readdirSync(absBase, { withFileTypes: true })
    .filter((d) => d.isDirectory() && !d.name.startsWith('.') && d.name !== '_raw')
    .map((d) => d.name)
    .sort((a, b) => b.localeCompare(a, 'zh-CN'))

  for (const sub of subdirs) {
    const subRel = path.join(relBase, sub)
    const subAbs = path.join(absBase, sub)
    const mdItems = listMdFilesInDir(subAbs, subRel)
    if (mdItems.length === 1) {
      items.push({ text: sub, link: mdItems[0].link })
    } else if (mdItems.length > 1) {
      items.push({
        text: sub,
        collapsed: true,
        items: mdItems,
      })
    }
  }
  return items
}

function buildSidebar(companies: CompanyMeta[]): DefaultTheme.Sidebar {
  const sidebar: DefaultTheme.SidebarItem[] = [
    {
      text: '投资研究总览',
      items: [
        { text: '关于与使用指南', link: '/' },
        { text: '笔记与研报目录', link: '/catalog' },
        { text: '检索与落点规范', link: '/AGENTS' },
      ],
    },
  ]

  for (const c of companies) {
    const fullCode = formatStockCode(c)
    const label = fullCode ? `${c.dirName} (${fullCode})` : c.dirName
    const companyRel = path.join('公司', c.dirName)
    const companyAbs = path.join(ROOT_DIR, companyRel)
    const items: DefaultTheme.SidebarItem[] = []

    if (fs.existsSync(path.join(companyAbs, 'README.md'))) {
      items.push({ text: '公司总览', link: toWebLink(path.join(companyRel, 'README.md')) })
    }

    if (fs.existsSync(path.join(companyAbs, '时间轴.html'))) {
      items.push({
        text: '时间轴与承诺对账',
        link: `/公司/${c.dirName}/时间轴.html`,
        target: '_self',
      })
    }

    const noteItems = listMdFilesInDir(
      path.join(companyAbs, '笔记'),
      path.join(companyRel, '笔记'),
      true,
    )
    if (noteItems.length > 0) {
      items.push({ text: '自研笔记', collapsed: false, items: noteItems })
    }

    const researchItems = listResearchItems(c.dirName)
    if (researchItems.length > 0) {
      items.push({ text: '研报与专题', collapsed: true, items: researchItems })
    }

    if (fs.existsSync(path.join(companyAbs, 'index.md'))) {
      items.push({
        text: isAShare(c) ? '巨潮公告索引' : (isUSStock(c) ? 'SEC 公告索引' : '港交所公告索引'),
        link: toWebLink(path.join(companyRel, 'index.md')),
      })
    }

    const docItems: DefaultTheme.SidebarItem[] = []
    if (fs.existsSync(path.join(companyAbs, 'AGENTS.md'))) {
      docItems.push({ text: '检索规范 (AGENTS)', link: toWebLink(path.join(companyRel, 'AGENTS.md')) })
    }
    docItems.push(
      ...listMdFilesInDir(path.join(companyAbs, 'docs'), path.join(companyRel, 'docs')),
    )
    if (docItems.length > 0) {
      items.push({ text: '建库与规范', collapsed: true, items: docItems })
    }

    sidebar.push({
      text: label,
      collapsed: false,
      items,
    })
  }

  return sidebar
}

function buildHkexMaps(companies: CompanyMeta[]): {
  rawUrlMap: Map<string, string>
  mdToPdfUrlMap: Map<string, string>
} {
  const rawUrlMap = new Map<string, string>()
  const mdToPdfUrlMap = new Map<string, string>()
  for (const c of companies) {
    const manifestPath = path.join(COMPANIES_DIR, c.dirName, '公告', 'manifest.jsonl')
    if (!fs.existsSync(manifestPath)) continue
    const lines = fs.readFileSync(manifestPath, 'utf-8').split('\n')
    for (const line of lines) {
      const trimmed = line.trim()
      if (!trimmed) continue
      try {
        const rec = JSON.parse(trimmed)
        const remoteUrl: string | undefined = rec.url_zh || rec.url_en || rec.local?.source_url
        if (!remoteUrl) continue
        if (rec.local?.pdf) {
          rawUrlMap.set(`${c.dirName}/公告/${rec.local.pdf}`, remoteUrl)
        }
        if (rec.local?.html) {
          rawUrlMap.set(`${c.dirName}/公告/${rec.local.html}`, remoteUrl)
        }
        if (rec.local?.index) {
          rawUrlMap.set(`${c.dirName}/公告/${rec.local.index}`, remoteUrl)
        }
        if (rec.markdown?.path) {
          mdToPdfUrlMap.set(`${c.dirName}/公告/${rec.markdown.path}`, remoteUrl)
        }
        if (Array.isArray(rec.local?.parts)) {
          for (const part of rec.local.parts) {
            if (part?.pdf && part?.url) {
              rawUrlMap.set(`${c.dirName}/公告/${part.pdf}`, part.url)
            }
          }
        }
      } catch {
        // skip invalid line
      }
    }
  }
  return { rawUrlMap, mdToPdfUrlMap }
}

function copyDirRecursive(src: string, dest: string) {
  if (!fs.existsSync(src)) return
  fs.mkdirSync(dest, { recursive: true })
  for (const entry of fs.readdirSync(src, { withFileTypes: true })) {
    const s = path.join(src, entry.name)
    const d = path.join(dest, entry.name)
    if (entry.isDirectory()) {
      copyDirRecursive(s, d)
    } else if (entry.isFile()) {
      fs.copyFileSync(s, d)
    }
  }
}

const companies = listCompanies()
const companyStats = {
  total: companies.length,
  hk: companies.filter((c) => !isAShare(c) && !isUSStock(c)).length,
  us: companies.filter((c) => isUSStock(c)).length,
  ashare: companies.filter((c) => isAShare(c)).length,
}
const { rawUrlMap: hkexRawUrlMap, mdToPdfUrlMap } = buildHkexMaps(companies)

export default defineConfig({
  base: '/investment-research/',
  lang: 'zh-CN',
  title: '投资研究档案',
  description: 'AI 投研，涵盖港股、美股、A 股，开箱即用。官方公告全量归档与 WorkBuddy 自然语言检索。',
  head: [
    ['meta', { property: 'og:type', content: 'website' }],
    ['meta', { property: 'og:title', content: 'AI 投研档案｜涵盖港股、美股、A 股，开箱即用' }],
    ['meta', { property: 'og:description', content: '官方公告全量 Markdown 归档 × WorkBuddy 零代码自然语言检索，开源免费。' }],
    ['meta', { property: 'og:image', content: 'https://andywu1998.github.io/investment-research/og-cover.jpg' }],
    ['meta', { property: 'og:url', content: 'https://andywu1998.github.io/investment-research/' }],
    ['meta', { name: 'twitter:card', content: 'summary_large_image' }],
    ['meta', { name: 'twitter:image', content: 'https://andywu1998.github.io/investment-research/og-cover.jpg' }],
  ],
  lastUpdated: true,
  cleanUrls: true,
  ignoreDeadLinks: true,

  rewrites: {
    'README.md': 'index.md',
  },

  srcExclude: [
    '私密/**',
    '**/公告/markdown/**',
    '**/_raw/**',
    '**/.venv*/**',
    'node_modules/**',
  ],

  markdown: {
    config(md) {
      const defaultRender =
        md.renderer.rules.link_open ||
        ((tokens, idx, options, _env, self) => self.renderToken(tokens, idx, options))

      md.renderer.rules.link_open = (tokens, idx, options, env, self) => {
        const token = tokens[idx]
        const hrefIdx = token.attrIndex('href')
        if (hrefIdx >= 0 && token.attrs) {
          const rawHref = token.attrs[hrefIdx][1]
          if (rawHref && !/^(https?:|mailto:|#)/i.test(rawHref)) {
            let decoded = rawHref
            try {
              decoded = decodeURIComponent(rawHref)
            } catch {
              // keep rawHref
            }
            const relPath: string = env?.relativePath || ''
            // 0) 静态 HTML 页面（如 时间轴.html）跳过 VitePress SPA 路由，避免被拦截成 404
            if (/\.html(?:[?#]|$)/i.test(decoded)) {
              token.attrSet('target', '_self')
            }
            const companyMatch = relPath.match(/^公司\/([^/]+)\//)
            if (companyMatch) {
              const companyName = companyMatch[1]
              const cleaned = decoded.replace(/^\.\//, '')

              // 1) 公告/raw/* -> 映射到港交所披露易官方原文 URL
              if (cleaned.startsWith('公告/raw/')) {
                const hkexUrl = hkexRawUrlMap.get(`${companyName}/${cleaned}`)
                if (hkexUrl) {
                  token.attrs[hrefIdx][1] = hkexUrl
                  token.attrSet('target', '_self')
                }
              }
              // 2) 公告/markdown/* -> 映射到站内直读页 viewer.html（同域名打开，不跳 github.com）
              else if (cleaned.startsWith('公告/markdown/')) {
                const repoRel = `公司/${companyName}/${cleaned}`
                const backUrl = `/investment-research/${encodeURIComponent('公司')}/${encodeURIComponent(companyName)}/`
                const hkexPdf = mdToPdfUrlMap.get(`${companyName}/${cleaned}`) || ''
                const qs = new URLSearchParams({
                  file: repoRel,
                  back: backUrl,
                  ...(hkexPdf ? { pdf: hkexPdf } : {}),
                }).toString()
                token.attrs[hrefIdx][1] = `/investment-research/viewer.html?${qs}`
                token.attrSet('target', '_self')
              }
            }
          }
        }
        return defaultRender(tokens, idx, options, env, self)
      }
    },
  },

  buildEnd(siteConfig) {
    fs.copyFileSync(
      path.join(__dirname, 'viewer.html'),
      path.join(siteConfig.outDir, 'viewer.html'),
    )
    for (const c of companies) {
      const srcMd = path.join(COMPANIES_DIR, c.dirName, '公告', 'markdown')
      const dstMd = path.join(siteConfig.outDir, 'raw-md', '公司', c.dirName, '公告', 'markdown')
      copyDirRecursive(srcMd, dstMd)

      const srcTimeline = path.join(COMPANIES_DIR, c.dirName, '时间轴.html')
      if (fs.existsSync(srcTimeline)) {
        const dstTimelineDir = path.join(siteConfig.outDir, '公司', c.dirName)
        fs.mkdirSync(dstTimelineDir, { recursive: true })
        fs.copyFileSync(srcTimeline, path.join(dstTimelineDir, '时间轴.html'))
      }

      // Sync any non-announcement markdown files referenced by 时间轴.json so viewer.html can highlight them
      const srcTimelineJson = path.join(COMPANIES_DIR, c.dirName, '时间轴.json')
      if (fs.existsSync(srcTimelineJson)) {
        try {
          const tlData = JSON.parse(fs.readFileSync(srcTimelineJson, 'utf-8'))
          for (const ev of tlData.events || []) {
            for (const cite of ev.citations || []) {
              const relFile: string = cite?.file || ''
              if (!relFile || relFile.includes('..') || relFile.includes('/公告/markdown/')) continue
              const absSrc = path.join(ROOT_DIR, relFile)
              if (fs.existsSync(absSrc) && fs.statSync(absSrc).isFile()) {
                const absDst = path.join(siteConfig.outDir, 'raw-md', relFile)
                fs.mkdirSync(path.dirname(absDst), { recursive: true })
                fs.copyFileSync(absSrc, absDst)
              }
            }
          }
        } catch {
          // ignore malformed timeline json
        }
      }
    }
  },

  themeConfig: {
    // @ts-expect-error custom build-time stats for HomeHeroBanner
    companyStats,
    nav: [
      { text: '首页', link: '/' },
      { text: '笔记与研报目录', link: '/catalog' },
      {
        text: '跟踪公司',
        items: companies.map((c) => {
          const fullCode = formatStockCode(c)
          return {
            text: fullCode ? `${c.dirName} (${fullCode})` : c.dirName,
            link: toWebLink(path.join('公司', c.dirName, 'README.md')),
          }
        }),
      },
      { text: '规范', link: '/AGENTS' },
    ],

    sidebar: buildSidebar(companies),

    outline: {
      level: [2, 3],
      label: '本页目录',
    },

    search: {
      provider: 'local',
      options: {
        translations: {
          button: {
            buttonText: '搜索研究档案',
            buttonAriaLabel: '搜索研究档案',
          },
          modal: {
            noResultsText: '未找到相关内容',
            resetButtonTitle: '清除查询条件',
            footer: {
              selectText: '选择',
              navigateText: '切换',
              closeText: '关闭',
            },
          },
        },
      },
    },

    docFooter: {
      prev: '上一篇',
      next: '下一篇',
    },

    lastUpdated: {
      text: '最后更新',
    },

    editLink: {
      pattern: `${GITHUB_REPO}/edit/main/:path`,
      text: '在 GitHub 上查看 / 编辑',
    },

    socialLinks: [{ icon: 'github', link: GITHUB_REPO }],
  },
})
