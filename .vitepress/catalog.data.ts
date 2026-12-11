import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { defineLoader } from 'vitepress'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const ROOT_DIR = path.resolve(__dirname, '..')
const COMPANIES_DIR = path.join(ROOT_DIR, '公司')

export interface CatalogItem {
  id: string
  company: string
  fullCode: string
  category: 'note' | 'research'
  topic: string
  isTopicReadme: boolean
  title: string
  summary: string
  date: string
  link: string
}

export interface CompanyCatalog {
  dirName: string
  fullCode: string
  market: 'HK' | 'US' | 'A'
  companyLink: string
  notes: CatalogItem[]
  researches: CatalogItem[]
  totalCount: number
}

export interface CatalogData {
  stats: {
    totalItems: number
    noteCount: number
    researchCount: number
    activeCompanyCount: number
    totalCompanyCount: number
  }
  companies: CompanyCatalog[]
  allItems: CatalogItem[]
}

declare const data: CatalogData
export { data }

interface CompanyMeta {
  dirName: string
  code?: string
  exchange?: string
}

function readCompanyMeta(dirName: string): CompanyMeta {
  const jsonPath = path.join(COMPANIES_DIR, dirName, '公司.json')
  if (fs.existsSync(jsonPath)) {
    try {
      const parsed = JSON.parse(fs.readFileSync(jsonPath, 'utf-8'))
      return {
        dirName,
        code: parsed.code,
        exchange: parsed.exchange,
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
  return `${c.code}.${suffixMap[ex] || 'HK'}`
}

function detectMarket(c: CompanyMeta): 'HK' | 'US' | 'A' {
  const ex = (c.exchange || 'HKEX').toUpperCase()
  if (['SSE', 'SH', 'SZSE', 'SZ', 'BSE', 'BJ'].includes(ex)) return 'A'
  if (['NASDAQ', 'NYSE', 'AMEX', 'US'].includes(ex)) return 'US'
  return 'HK'
}

function toWebLink(relPath: string): string {
  return '/' + relPath.replace(/\\/g, '/').replace(/\.md$/i, '')
}

function parseFrontmatterAndHeading(content: string): {
  title: string
  summary: string
  date: string
} {
  let fmTitle = ''
  let fmSummary = ''
  let fmDate = ''
  let body = content

  if (content.startsWith('---\n') || content.startsWith('---\r\n')) {
    const endIdx = content.indexOf('\n---', 3)
    if (endIdx !== -1) {
      const fmBlock = content.slice(4, endIdx)
      body = content.slice(endIdx + 4)
      for (const rawLine of fmBlock.split(/\r?\n/)) {
        const m = rawLine.match(/^([a-zA-Z0-9_-]+):\s*(.+)$/)
        if (!m) continue
        const key = m[1].trim()
        const val = m[2].trim().replace(/^["']|["']$/g, '')
        if (key === 'title' && !fmTitle) fmTitle = val
        if (key === 'summary' && !fmSummary) fmSummary = val
        if ((key === 'published_at' || key === 'created_at' || key === 'date') && !fmDate) {
          const dm = val.match(/(\d{4}-\d{2}-\d{2})/)
          if (dm) fmDate = dm[1]
        }
      }
    }
  }

  let h1 = ''
  for (const rawLine of body.split(/\r?\n/)) {
    const line = rawLine.trim()
    if (line.startsWith('# ')) {
      h1 = line.slice(2).trim()
      break
    }
  }

  return {
    title: fmTitle || h1,
    summary: fmSummary,
    date: fmDate,
  }
}

function extractDateFromText(text: string): string {
  const iso = text.match(/(\d{4}-\d{2}-\d{2})/)
  if (iso) return iso[1]
  const compact = text.match(/(20\d{2})(\d{2})(\d{2})/)
  if (compact) return `${compact[1]}-${compact[2]}-${compact[3]}`
  return ''
}

function cleanFileTitle(fileName: string): string {
  return fileName
    .replace(/\.md$/i, '')
    .replace(/^\d{4}-\d{2}-\d{2}[-_]/, '')
    .replace(/_/g, ' ')
    .trim()
}

function cleanTopicName(dirName: string): string {
  return dirName
    .replace(/^\d{4}-\d{2}-\d{2}[-_]/, '')
    .replace(/_/g, ' · ')
    .trim()
}

function readMdItem(
  absPath: string,
  relPath: string,
  company: string,
  fullCode: string,
  category: 'note' | 'research',
  topicRaw = '',
): CatalogItem {
  const fileName = path.basename(absPath)
  const isTopicReadme = fileName.toLowerCase() === 'readme.md'
  let raw = ''
  try {
    raw = fs.readFileSync(absPath, 'utf-8')
  } catch {
    raw = ''
  }

  const parsed = parseFrontmatterAndHeading(raw)
  const fallbackTitle = isTopicReadme
    ? cleanTopicName(topicRaw) || '专题导读'
    : cleanFileTitle(fileName)
  const title = parsed.title || fallbackTitle
  const date =
    extractDateFromText(fileName) ||
    extractDateFromText(topicRaw) ||
    parsed.date ||
    ''

  return {
    id: relPath.replace(/\\/g, '/'),
    company,
    fullCode,
    category,
    topic: topicRaw ? cleanTopicName(topicRaw) : '',
    isTopicReadme,
    title,
    summary: parsed.summary,
    date,
    link: toWebLink(relPath),
  }
}

function scanCompanyNotes(company: string, fullCode: string): CatalogItem[] {
  const relBase = path.join('公司', company, '笔记')
  const absBase = path.join(ROOT_DIR, relBase)
  if (!fs.existsSync(absBase)) return []

  const items: CatalogItem[] = []
  const entries = fs.readdirSync(absBase, { withFileTypes: true })
  for (const e of entries) {
    if (!e.isFile() || !e.name.endsWith('.md')) continue
    if (e.name.toLowerCase() === 'readme.md') continue
    const absPath = path.join(absBase, e.name)
    const relPath = path.join(relBase, e.name)
    items.push(readMdItem(absPath, relPath, company, fullCode, 'note'))
  }

  return items.sort((a, b) => {
    if (a.date !== b.date) return b.date.localeCompare(a.date)
    return a.title.localeCompare(b.title, 'zh-CN')
  })
}

function scanCompanyResearch(company: string, fullCode: string): CatalogItem[] {
  const relBase = path.join('公司', company, '研报与专题')
  const absBase = path.join(ROOT_DIR, relBase)
  if (!fs.existsSync(absBase)) return []

  const items: CatalogItem[] = []
  const entries = fs.readdirSync(absBase, { withFileTypes: true })

  // 1. 直接放在 研报与专题/ 下的独立文章（跳过 README.md）
  for (const e of entries) {
    if (!e.isFile() || !e.name.endsWith('.md')) continue
    if (e.name.toLowerCase() === 'readme.md') continue
    items.push(
      readMdItem(
        path.join(absBase, e.name),
        path.join(relBase, e.name),
        company,
        fullCode,
        'research',
      ),
    )
  }

  // 2. 子目录专题（跳过 _raw 和隐藏目录）
  for (const e of entries) {
    if (!e.isDirectory() || e.name.startsWith('.') || e.name === '_raw') continue
    const subAbs = path.join(absBase, e.name)
    const subRel = path.join(relBase, e.name)
    const subEntries = fs
      .readdirSync(subAbs, { withFileTypes: true })
      .filter((f) => f.isFile() && f.name.endsWith('.md'))
      .sort((a, b) => {
        const aReadme = a.name.toLowerCase() === 'readme.md' ? 0 : 1
        const bReadme = b.name.toLowerCase() === 'readme.md' ? 0 : 1
        if (aReadme !== bReadme) return aReadme - bReadme
        return a.name.localeCompare(b.name, 'zh-CN')
      })

    for (const f of subEntries) {
      items.push(
        readMdItem(
          path.join(subAbs, f.name),
          path.join(subRel, f.name),
          company,
          fullCode,
          'research',
          e.name,
        ),
      )
    }
  }

  return items.sort((a, b) => {
    if (a.date !== b.date) return b.date.localeCompare(a.date)
    if (a.topic !== b.topic) return a.topic.localeCompare(b.topic, 'zh-CN')
    if (a.isTopicReadme !== b.isTopicReadme) return a.isTopicReadme ? -1 : 1
    return a.title.localeCompare(b.title, 'zh-CN')
  })
}

export default defineLoader({
  watch: ['../公司/*/笔记/**/*.md', '../公司/*/研报与专题/**/*.md', '../公司/*/公司.json'],
  load(): CatalogData {
    if (!fs.existsSync(COMPANIES_DIR)) {
      return {
        stats: {
          totalItems: 0,
          noteCount: 0,
          researchCount: 0,
          activeCompanyCount: 0,
          totalCompanyCount: 0,
        },
        companies: [],
        allItems: [],
      }
    }

    const dirNames = fs
      .readdirSync(COMPANIES_DIR, { withFileTypes: true })
      .filter((d) => d.isDirectory() && !d.name.startsWith('.'))
      .map((d) => d.name)
      .sort((a, b) => a.localeCompare(b, 'zh-CN'))

    const companies: CompanyCatalog[] = dirNames.map((dirName) => {
      const meta = readCompanyMeta(dirName)
      const fullCode = formatStockCode(meta)
      const notes = scanCompanyNotes(dirName, fullCode)
      const researches = scanCompanyResearch(dirName, fullCode)
      return {
        dirName,
        fullCode,
        market: detectMarket(meta),
        companyLink: toWebLink(path.join('公司', dirName, 'README.md')),
        notes,
        researches,
        totalCount: notes.length + researches.length,
      }
    })

    // 有内容的公司排在前面（按条目数降序，再按名称排序），暂无内容的放后面
    companies.sort((a, b) => {
      if ((a.totalCount > 0) !== (b.totalCount > 0)) return b.totalCount - a.totalCount
      if (a.totalCount !== b.totalCount) return b.totalCount - a.totalCount
      return a.dirName.localeCompare(b.dirName, 'zh-CN')
    })

    const allItems = companies
      .flatMap((c) => [...c.notes, ...c.researches])
      .sort((a, b) => {
        if (a.date !== b.date) return b.date.localeCompare(a.date)
        return a.title.localeCompare(b.title, 'zh-CN')
      })

    const noteCount = companies.reduce((sum, c) => sum + c.notes.length, 0)
    const researchCount = companies.reduce((sum, c) => sum + c.researches.length, 0)
    const activeCompanyCount = companies.filter((c) => c.totalCount > 0).length

    return {
      stats: {
        totalItems: noteCount + researchCount,
        noteCount,
        researchCount,
        activeCompanyCount,
        totalCompanyCount: companies.length,
      },
      companies,
      allItems,
    }
  },
})
