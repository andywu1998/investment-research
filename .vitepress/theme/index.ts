import { h } from 'vue'
import DefaultTheme from 'vitepress/theme'
import { useData } from 'vitepress'

const HomeStatsBanner = {
  setup() {
    const { page, theme } = useData()
    return () => {
      const rel = page.value?.relativePath || ''
      if (rel !== 'index.md' && rel !== 'README.md') {
        return null
      }
      const stats = (theme.value as any)?.companyStats || { total: 0, hk: 0, us: 0, ashare: 0 }
      const parts: string[] = []
      if (stats.hk) parts.push(`港股 ${stats.hk}`)
      if (stats.us) parts.push(`美股 ${stats.us}`)
      if (stats.ashare) parts.push(`A 股 ${stats.ashare}`)
      const breakdown = parts.length ? `（${parts.join(' · ')}）` : ''
      return h(
        'div',
        {
          style: {
            marginBottom: '24px',
            padding: '16px 20px',
            borderRadius: '10px',
            borderLeft: '4px solid var(--vp-c-brand-1)',
            background: 'var(--vp-c-bg-soft)',
            lineHeight: '1.75',
          },
        },
        [
          h(
            'div',
            { style: { fontWeight: '700', fontSize: '16px', color: 'var(--vp-c-text-1)' } },
            'AI 投研，涵盖港股、美股、A 股，开箱即用。',
          ),
          h(
            'div',
            { style: { marginTop: '4px', fontSize: '14px', color: 'var(--vp-c-text-2)' } },
            `已自动收录 ${stats.total} 家跟踪公司${breakdown} · 官方公告全量 Markdown 归档 · 零代码用 WorkBuddy 提问并带页码出处`,
          ),
          h(
            'div',
            {
              style: {
                marginTop: '14px',
                display: 'flex',
                flexWrap: 'wrap',
                alignItems: 'center',
                gap: '12px',
              },
            },
            [
              h(
                'a',
                {
                  href: '/investment-research/catalog',
                  style: {
                    display: 'inline-flex',
                    alignItems: 'center',
                    gap: '6px',
                    padding: '8px 16px',
                    borderRadius: '8px',
                    background: 'var(--vp-c-brand-1)',
                    color: '#ffffff',
                    fontSize: '14px',
                    fontWeight: '600',
                    textDecoration: 'none',
                  },
                },
                '📚 浏览全部笔记与研报目录 →',
              ),
              h(
                'span',
                { style: { fontSize: '13px', color: 'var(--vp-c-text-2)' } },
                '只看自研笔记与研报专题，不含交易所官方公告',
              ),
            ],
          ),
        ],
      )
    }
  },
}

const DocFooterHook = {
  setup() {
    const { page } = useData()
    return () => {
      const rel = page.value?.relativePath || ''
      if (!rel || rel === 'index.md' || rel === 'README.md' || rel === 'about.md') {
        return null
      }
      return h(
        'div',
        {
          style: {
            marginTop: '36px',
            padding: '14px 18px',
            borderRadius: '10px',
            border: '1px solid var(--vp-c-divider)',
            background: 'var(--vp-c-bg-soft)',
            fontSize: '14px',
            lineHeight: '1.7',
            color: 'var(--vp-c-text-2)',
          },
        },
        [
          '本档案库免费开源，涵盖港股、美股、A 股 AI 投研资料。觉得有帮助的话，欢迎回到 ',
          h(
            'a',
            {
              href: '/investment-research/',
              style: { color: 'var(--vp-c-brand-1)', fontWeight: '600' },
            },
            '首页（关于与使用指南）',
          ),
          ' 了解如何用 WorkBuddy 零代码本地更新、添加个人微信或加入永久交流群。',
        ],
      )
    }
  },
}

export default {
  extends: DefaultTheme,
  Layout() {
    return h(DefaultTheme.Layout, null, {
      'doc-before': () => h(HomeStatsBanner),
      'doc-after': () => h(DocFooterHook),
    })
  },
  enhanceApp({ router }: { router: any }) {
    if (typeof window !== 'undefined') {
      const prev = router.onBeforeRouteChange
      router.onBeforeRouteChange = async (to: string) => {
        const cleanTo = to.split(/[?#]/)[0]
        if (/\.html$/i.test(cleanTo)) {
          window.location.href = to
          return false
        }
        return prev ? prev(to) : true
      }
    }
  },
}
