<script setup lang="ts">
import { computed, ref } from 'vue'
import { withBase } from 'vitepress'
import { data as catalog } from '../catalog.data'

type CategoryFilter = 'all' | 'note' | 'research'
type ViewMode = 'company' | 'timeline'

const categoryFilter = ref<CategoryFilter>('all')
const selectedCompany = ref<string>('all')
const viewMode = ref<ViewMode>('company')
const keyword = ref<string>('')

const activeCompanies = computed(() =>
  catalog.companies.filter((c) => c.totalCount > 0),
)

const emptyCompanies = computed(() =>
  catalog.companies.filter((c) => c.totalCount === 0),
)

function matchesItem(item: {
  category: 'note' | 'research'
  company: string
  title: string
  topic: string
  summary: string
  date: string
}) {
  if (categoryFilter.value !== 'all' && item.category !== categoryFilter.value) {
    return false
  }
  if (selectedCompany.value !== 'all' && item.company !== selectedCompany.value) {
    return false
  }
  const kw = keyword.value.trim().toLowerCase()
  if (!kw) return true
  return (
    item.title.toLowerCase().includes(kw) ||
    item.company.toLowerCase().includes(kw) ||
    item.topic.toLowerCase().includes(kw) ||
    item.summary.toLowerCase().includes(kw) ||
    item.date.includes(kw)
  )
}

const filteredCompanies = computed(() => {
  return activeCompanies.value
    .filter((c) => selectedCompany.value === 'all' || c.dirName === selectedCompany.value)
    .map((c) => ({
      ...c,
      notes: c.notes.filter(matchesItem),
      researches: c.researches.filter(matchesItem),
    }))
    .filter((c) => c.notes.length > 0 || c.researches.length > 0)
})

const filteredTimeline = computed(() =>
  catalog.allItems.filter(matchesItem),
)

const visibleCount = computed(() => filteredTimeline.value.length)
</script>

<template>
  <div class="catalog-root">
    <!-- 顶部统计卡片 -->
    <div class="catalog-summary">
      <div class="summary-grid">
        <div class="stat-card">
          <div class="stat-value">{{ catalog.stats.totalItems }}</div>
          <div class="stat-label">全部收录篇数</div>
        </div>
        <div class="stat-card">
          <div class="stat-value">{{ catalog.stats.noteCount }}</div>
          <div class="stat-label">自研笔记</div>
        </div>
        <div class="stat-card">
          <div class="stat-value">{{ catalog.stats.researchCount }}</div>
          <div class="stat-label">研报与专题</div>
        </div>
        <div class="stat-card">
          <div class="stat-value">
            {{ catalog.stats.activeCompanyCount }} / {{ catalog.stats.totalCompanyCount }}
          </div>
          <div class="stat-label">已有内容公司 / 跟踪公司</div>
        </div>
      </div>
      <p class="summary-note">
        本目录在构建时自动扫描全部公司的「自研笔记」与「研报与专题」，<strong>不包含交易所官方公告</strong>（如需查阅官方公告，可从对应公司的公告索引进入）。
      </p>
    </div>

    <!-- 筛选栏 -->
    <div class="catalog-controls">
      <div class="control-row">
        <div class="pill-group" role="tablist" aria-label="按内容类型筛选">
          <button
            type="button"
            class="pill-btn"
            :class="{ active: categoryFilter === 'all' }"
            @click="categoryFilter = 'all'"
          >
            全部 ({{ catalog.stats.totalItems }})
          </button>
          <button
            type="button"
            class="pill-btn"
            :class="{ active: categoryFilter === 'note' }"
            @click="categoryFilter = 'note'"
          >
            自研笔记 ({{ catalog.stats.noteCount }})
          </button>
          <button
            type="button"
            class="pill-btn"
            :class="{ active: categoryFilter === 'research' }"
            @click="categoryFilter = 'research'"
          >
            研报与专题 ({{ catalog.stats.researchCount }})
          </button>
        </div>

        <div class="pill-group" role="tablist" aria-label="切换浏览方式">
          <button
            type="button"
            class="pill-btn"
            :class="{ active: viewMode === 'company' }"
            @click="viewMode = 'company'"
          >
            按公司分组
          </button>
          <button
            type="button"
            class="pill-btn"
            :class="{ active: viewMode === 'timeline' }"
            @click="viewMode = 'timeline'"
          >
            按时间倒序
          </button>
        </div>
      </div>

      <div class="control-row">
        <div class="company-chips">
          <button
            type="button"
            class="chip-btn"
            :class="{ active: selectedCompany === 'all' }"
            @click="selectedCompany = 'all'"
          >
            全部公司
          </button>
          <button
            v-for="c in activeCompanies"
            :key="c.dirName"
            type="button"
            class="chip-btn"
            :class="{ active: selectedCompany === c.dirName }"
            @click="selectedCompany = c.dirName"
          >
            {{ c.dirName }}
            <span class="chip-count">{{ c.totalCount }}</span>
          </button>
        </div>

        <input
          v-model="keyword"
          type="search"
          class="filter-input"
          placeholder="筛选标题、专题或公司…"
          aria-label="筛选目录"
        />
      </div>
    </div>

    <div v-if="visibleCount === 0" class="empty-state">
      没有符合当前筛选条件的笔记或研报。
    </div>

    <!-- 视图 1：按公司分组 -->
    <div v-else-if="viewMode === 'company'" class="company-sections">
      <section
        v-for="company in filteredCompanies"
        :key="company.dirName"
        class="company-section"
      >
        <div class="company-header">
          <div class="company-title-wrap">
            <h2 class="company-title">
              <a :href="withBase(company.companyLink)">{{ company.dirName }}</a>
            </h2>
            <span v-if="company.fullCode" class="company-code">{{ company.fullCode }}</span>
          </div>
          <div class="company-counts">
            <span v-if="company.notes.length">笔记 {{ company.notes.length }}</span>
            <span v-if="company.notes.length && company.researches.length"> · </span>
            <span v-if="company.researches.length">研报与专题 {{ company.researches.length }}</span>
          </div>
        </div>

        <div v-if="company.notes.length > 0" class="category-block">
          <h3 class="category-heading">自研笔记</h3>
          <ul class="item-list">
            <li v-for="item in company.notes" :key="item.id" class="item-row">
              <a :href="withBase(item.link)" class="item-link">
                <div class="item-main">
                  <span class="badge badge-note">笔记</span>
                  <span class="item-title">{{ item.title }}</span>
                </div>
                <span v-if="item.date" class="item-date">{{ item.date }}</span>
              </a>
              <p v-if="item.summary" class="item-summary">{{ item.summary }}</p>
            </li>
          </ul>
        </div>

        <div v-if="company.researches.length > 0" class="category-block">
          <h3 class="category-heading">研报与专题</h3>
          <ul class="item-list">
            <li v-for="item in company.researches" :key="item.id" class="item-row">
              <a :href="withBase(item.link)" class="item-link">
                <div class="item-main">
                  <span class="badge badge-research">
                    {{ item.isTopicReadme ? '专题导读' : '研报' }}
                  </span>
                  <span v-if="item.topic" class="topic-tag">{{ item.topic }}</span>
                  <span class="item-title">{{ item.title }}</span>
                </div>
                <span v-if="item.date" class="item-date">{{ item.date }}</span>
              </a>
              <p v-if="item.summary" class="item-summary">{{ item.summary }}</p>
            </li>
          </ul>
        </div>
      </section>
    </div>

    <!-- 视图 2：按时间倒序 -->
    <div v-else class="timeline-section">
      <ul class="item-list">
        <li v-for="item in filteredTimeline" :key="item.id" class="item-row">
          <a :href="withBase(item.link)" class="item-link">
            <div class="item-main">
              <span
                class="badge"
                :class="item.category === 'note' ? 'badge-note' : 'badge-research'"
              >
                {{ item.category === 'note' ? '笔记' : item.isTopicReadme ? '专题导读' : '研报' }}
              </span>
              <span class="company-tag">{{ item.company }}</span>
              <span v-if="item.topic" class="topic-tag">{{ item.topic }}</span>
              <span class="item-title">{{ item.title }}</span>
            </div>
            <span v-if="item.date" class="item-date">{{ item.date }}</span>
          </a>
          <p v-if="item.summary" class="item-summary">{{ item.summary }}</p>
        </li>
      </ul>
    </div>

    <!-- 暂无笔记或研报的公司 -->
    <div v-if="emptyCompanies.length > 0 && selectedCompany === 'all' && !keyword.trim()" class="pending-companies">
      <div class="pending-title">
        以下已建档公司目前暂无自研笔记或研报专题（已收录官方公告，可点进公司页查看）：
      </div>
      <div class="pending-links">
        <a
          v-for="c in emptyCompanies"
          :key="c.dirName"
          :href="withBase(c.companyLink)"
          class="pending-link"
        >
          {{ c.dirName }}
          <span v-if="c.fullCode" class="pending-code">({{ c.fullCode }})</span>
        </a>
      </div>
    </div>
  </div>
</template>

<style scoped>
.catalog-root {
  margin-top: 16px;
}

.catalog-summary {
  padding: 18px 20px;
  border-radius: 12px;
  background: var(--vp-c-bg-soft);
  border: 1px solid var(--vp-c-divider);
  margin-bottom: 20px;
}

.summary-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
}

@media (max-width: 640px) {
  .summary-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

.stat-card {
  padding: 10px 12px;
  border-radius: 8px;
  background: var(--vp-c-bg);
  border: 1px solid var(--vp-c-divider);
}

.stat-value {
  font-size: 22px;
  font-weight: 700;
  color: var(--vp-c-brand-1);
  line-height: 1.3;
}

.stat-label {
  font-size: 12px;
  color: var(--vp-c-text-2);
  margin-top: 2px;
}

.summary-note {
  margin: 14px 0 0;
  font-size: 13px;
  color: var(--vp-c-text-2);
  line-height: 1.6;
}

.catalog-controls {
  display: flex;
  flex-direction: column;
  gap: 12px;
  margin-bottom: 24px;
}

.control-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.pill-group {
  display: inline-flex;
  flex-wrap: wrap;
  gap: 6px;
}

.pill-btn {
  padding: 6px 12px;
  border-radius: 999px;
  font-size: 13px;
  font-weight: 500;
  border: 1px solid var(--vp-c-divider);
  background: var(--vp-c-bg-soft);
  color: var(--vp-c-text-2);
  cursor: pointer;
  transition: all 0.15s ease;
}

.pill-btn:hover {
  border-color: var(--vp-c-brand-1);
  color: var(--vp-c-brand-1);
}

.pill-btn.active {
  background: var(--vp-c-brand-1);
  border-color: var(--vp-c-brand-1);
  color: var(--vp-c-white, #fff);
}

.company-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.chip-btn {
  padding: 4px 10px;
  border-radius: 6px;
  font-size: 13px;
  border: 1px solid var(--vp-c-divider);
  background: var(--vp-c-bg);
  color: var(--vp-c-text-2);
  cursor: pointer;
  transition: all 0.15s ease;
}

.chip-btn:hover {
  border-color: var(--vp-c-brand-1);
  color: var(--vp-c-text-1);
}

.chip-btn.active {
  border-color: var(--vp-c-brand-1);
  background: var(--vp-c-brand-soft);
  color: var(--vp-c-brand-1);
  font-weight: 600;
}

.chip-count {
  margin-left: 4px;
  font-size: 11px;
  opacity: 0.75;
}

.filter-input {
  min-width: 210px;
  padding: 6px 12px;
  border-radius: 8px;
  border: 1px solid var(--vp-c-divider);
  background: var(--vp-c-bg);
  color: var(--vp-c-text-1);
  font-size: 13px;
}

.filter-input:focus {
  outline: none;
  border-color: var(--vp-c-brand-1);
}

.company-sections {
  display: flex;
  flex-direction: column;
  gap: 28px;
}

.company-section {
  padding: 18px 20px;
  border-radius: 12px;
  border: 1px solid var(--vp-c-divider);
  background: var(--vp-c-bg);
}

.company-header {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
  padding-bottom: 12px;
  border-bottom: 1px solid var(--vp-c-divider);
  margin-bottom: 14px;
}

.company-title-wrap {
  display: flex;
  align-items: baseline;
  gap: 10px;
}

.company-title {
  margin: 0 !important;
  padding: 0 !important;
  border: none !important;
  font-size: 20px !important;
  font-weight: 700;
}

.company-title a {
  color: var(--vp-c-text-1);
  text-decoration: none;
}

.company-title a:hover {
  color: var(--vp-c-brand-1);
}

.company-code {
  font-family: var(--vp-font-family-mono);
  font-size: 12px;
  padding: 2px 6px;
  border-radius: 4px;
  background: var(--vp-c-bg-soft);
  color: var(--vp-c-text-2);
}

.company-counts {
  font-size: 13px;
  color: var(--vp-c-text-2);
}

.category-block + .category-block {
  margin-top: 18px;
}

.category-heading {
  margin: 0 0 8px !important;
  font-size: 14px !important;
  font-weight: 600;
  color: var(--vp-c-text-2);
}

.item-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.item-row {
  padding: 8px 10px;
  border-radius: 8px;
  transition: background 0.15s ease;
}

.item-row:hover {
  background: var(--vp-c-bg-soft);
}

.item-link {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  text-decoration: none !important;
  color: var(--vp-c-text-1);
}

.item-main {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  line-height: 1.5;
}

.item-title {
  font-weight: 500;
  color: var(--vp-c-text-1);
}

.item-row:hover .item-title {
  color: var(--vp-c-brand-1);
}

.item-date {
  flex-shrink: 0;
  font-family: var(--vp-font-family-mono);
  font-size: 12px;
  color: var(--vp-c-text-3);
  margin-top: 2px;
}

.item-summary {
  margin: 4px 0 0 !important;
  font-size: 13px;
  color: var(--vp-c-text-2);
  line-height: 1.5;
}

.badge {
  display: inline-block;
  padding: 1px 7px;
  border-radius: 4px;
  font-size: 11px;
  font-weight: 600;
  line-height: 1.6;
  flex-shrink: 0;
}

.badge-note {
  background: var(--vp-c-brand-soft);
  color: var(--vp-c-brand-1);
}

.badge-research {
  background: var(--vp-c-tip-soft);
  color: var(--vp-c-tip-1);
}

.company-tag {
  font-size: 12px;
  font-weight: 600;
  color: var(--vp-c-text-2);
  padding: 1px 6px;
  border-radius: 4px;
  background: var(--vp-c-bg-soft);
}

.topic-tag {
  font-size: 12px;
  color: var(--vp-c-text-2);
  padding: 1px 6px;
  border-radius: 4px;
  border: 1px solid var(--vp-c-divider);
}

.empty-state {
  padding: 36px 20px;
  text-align: center;
  color: var(--vp-c-text-2);
  border-radius: 10px;
  background: var(--vp-c-bg-soft);
}

.pending-companies {
  margin-top: 28px;
  padding: 14px 18px;
  border-radius: 10px;
  background: var(--vp-c-bg-soft);
  border: 1px dashed var(--vp-c-divider);
}

.pending-title {
  font-size: 13px;
  color: var(--vp-c-text-2);
  margin-bottom: 10px;
}

.pending-links {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.pending-link {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px 10px;
  border-radius: 6px;
  font-size: 13px;
  background: var(--vp-c-bg);
  border: 1px solid var(--vp-c-divider);
  color: var(--vp-c-text-1);
  text-decoration: none !important;
}

.pending-link:hover {
  border-color: var(--vp-c-brand-1);
  color: var(--vp-c-brand-1);
}

.pending-code {
  font-family: var(--vp-font-family-mono);
  font-size: 11px;
  color: var(--vp-c-text-3);
}
</style>
