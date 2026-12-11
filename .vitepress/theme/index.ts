import { h } from 'vue'
import DefaultTheme from 'vitepress/theme'
import { useData } from 'vitepress'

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
      'doc-after': () => h(DocFooterHook),
    })
  },
}
