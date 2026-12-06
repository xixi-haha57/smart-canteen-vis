<script setup lang="ts">
import { ArrowUpRight, Clock3, GitBranch, Network, ShieldCheck, Utensils } from '@lucide/vue'
import Stage05Experiments from './Stage05Experiments.vue'
import CampusSurvey from './CampusSurvey.vue'

const dining = ['入场', '排队', '取餐', '找座', '就餐', '离场']
const showExperiments = () => document.getElementById('experiments')?.scrollIntoView()

const pipeline = [
  { title: '仿真就餐行为', detail: '用可复现的配置模拟入场、排队、取餐、找座、就餐和离场。' },
  { title: '构建时序接触网络', detail: '按 20 秒记录位置，从同一食堂、同一楼层内的空间距离识别接触。' },
  { title: '滑动窗口与并集', detail: '聚合同一窗口内的节点与边，再用左右窗口的并集建立分量映射。' },
  { title: '计算 H₀ 与尺度', detail: '求精确持续区间，用相邻尺度的瓶颈距离分析拓扑变化。' },
  { title: '核对成员与联动', detail: '验证条带成员的连续性及分量覆盖，把通过检验的条带与网络联动。' },
]
</script>

<template>
  <section class="page-heading">
    <h1>技术探索</h1>
  </section>
  <div class="technology">
    <CampusSurvey />
    <section class="technology-hero">
      <div>
        <p>集中下课时，人群在哪里形成、扩散和分开？食序用可复现的校园就餐仿真，把食堂内的接触关系组织成一张可随时间探索的网络。</p>
        <div class="hero-actions">
          <button class="hero-link" type="button" @click="showExperiments">查看对照实验 <ArrowUpRight :size="17" /></button>
          <RouterLink class="hero-link" to="/analysis">打开工作台 <ArrowUpRight :size="17" /></RouterLink>
        </div>
      </div>
      <div class="hero-facts">
        <div><strong>4</strong><span>校园就餐场景</span></div>
        <div><strong>20 秒</strong><span>基础采样间隔</span></div>
        <div><strong>H₀</strong><span>连通分量持续性</span></div>
      </div>
    </section>
    <section class="panel pipeline" aria-labelledby="pipeline">
      <h2 id="pipeline">从就餐行为到人群演化图</h2>
      <ol class="dining-flow" aria-label="就餐行为流程">
        <li v-for="step in dining" :key="step">{{ step }}</li>
      </ol>
      <ol>
        <li v-for="stage in pipeline" :key="stage.title"><h3>{{ stage.title }}</h3><p>{{ stage.detail }}</p></li>
      </ol>
    </section>
    <div class="technology-grid">
      <article class="panel">
        <Utensils :size="23" aria-hidden="true" />
        <h2>校园仿真与时序网络</h2>
        <p>场景包括正常午餐、集中下课、部分窗口关闭和错峰就餐。学生以合成 ID 记录，模拟人流、窗口服务、座位容量及位置。完整在场人群口径保留孤立节点，接触端点口径只包含观察窗内至少发生过一次接触的学生。</p>
      </article>
      <article class="panel">
        <Clock3 :size="23" aria-hidden="true" />
        <h2>滑动时间窗口</h2>
        <p>在时刻 k 取左右各 r/2 个采样步长，构造包含两端的窗口。靠近序列两端时按数据边界截断。连续窗口通过并集相连，分析以原始窗口和并集交替形成的序列为输入。</p>
        <details>
          <summary>专业窗口记号</summary>
          <p class="formula">G<sub>k</sub> → G<sub>k</sub> ∪ G<sub>k+1</sub> ← G<sub>k+1</sub></p>
        </details>
      </article>
      <article class="panel">
        <GitBranch :size="23" aria-hidden="true" />
        <h2>怎样阅读彩色条形码</h2>
        <p>每条的两端对应连通结构的出生和终止，厚度随成员数量变化，四种颜色表示年级组成。合并和分裂来自相邻窗口与并集的分量映射。只有完成成员验证的尺度开放条带与网络的成员联动。</p>
      </article>
      <article class="panel">
        <Network :size="23" aria-hidden="true" />
        <h2>怎样比较两个尺度</h2>
        <p>固定同一个观察时刻，左右使用不同长度的时间窗口。跨度增大时，更早或更晚出现的接触也可能连入当前网络。推荐曲线扣除滑动窗引入的基线变化，归一化后没有显著正峰时可手动选用已发布尺度。</p>
      </article>
    </div>
    <Stage05Experiments />
    <div class="technology-grid details-grid">
      <article class="panel">
        <h2>已有数学验证</h2>
        <p>在 9 个构造网络与 40 个随机小图上，对所有子区间核对独立广义秩。另有 3 组图与论文作者实现的区间多重集交叉核对。发布时还检查输入摘要、快照、结构事件、条带成员覆盖和连续性。</p>
      </article>
      <article class="panel">
        <ShieldCheck :size="23" aria-hidden="true" />
        <h2>数据来源与隐私</h2>
        <p>聚雅与荟贤用于场景命名。窗口数、座位容量和服务参数是模型假设。仿真使用数据契约 1.2.0，学生 ID 与轨迹由模型生成。空间邻近是接触代理，窗口内累计出现的联系可来自不同时刻。真实校园调研来自脱敏问卷。</p>
      </article>
    </div>
    <section class="panel references">
      <h2>研究引用与开发说明</h2>
      <p>人群可视化基于 Tinarrage 等人的 ZigzagNetVis 研究。项目使用 AI 辅助代码开发、测试编写和文档整理，展示数据和统计结论来自项目的仿真、计算及校验程序。</p>
      <a href="https://visualdslab.com/papers/ZigzagNetVis/" target="_blank" rel="noopener noreferrer">查看原论文 <ArrowUpRight :size="15" /></a>
      <a href="https://github.com/raphaeltinarrage/ZigzagNetVis" target="_blank" rel="noopener noreferrer">查看论文开源代码 <ArrowUpRight :size="15" /></a>
    </section>
  </div>
</template>

<style scoped>
.technology { display: grid; gap: 1rem; margin-block-end: 1rem; }
.technology-hero { background: #173e32; color: #fffefa; border-radius: 14px; padding: clamp(1.2rem, 3vw, 2.75rem); display: grid; grid-template-columns: 1.25fr 1fr; gap: 1.5rem; align-items: end; }
.technology-hero p { margin-block-end: 1rem; color: #e3eee4; max-width: 35rem; }
.hero-link, .references a { display: inline-flex; gap: .4rem; align-items: center; font-weight: 650; text-underline-offset: 4px; }
.hero-link { color: #f2c695; }
.hero-actions { display: flex; flex-wrap: wrap; gap: .9rem; }
.hero-actions button { background: #f2c695; color: #173e32; padding: .35rem .65rem; border: 0; border-radius: 6px; font: inherit; font-weight: 650; cursor: pointer; }
.hero-facts { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: .5rem; }
.hero-facts div { border-left: 1px solid #71a184; padding: .25rem .65rem; }
.hero-facts strong { display: block; font-size: clamp(1.35rem, 3vw, 2.35rem); line-height: 1.25; white-space: nowrap; }
.hero-facts span { color: #d6e6d9; font-size: 16px; }
.pipeline ol { list-style: none; display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: .6rem; padding: 0; margin: .8rem 0 0; }
.pipeline li { border-top: 3px solid #4d9773; background: #f2f6ed; padding: .65rem; border-radius: 6px; }
.pipeline li:last-child { border-color: #d7a16a; }
.pipeline h3 { font-size: 16px; margin: 0 0 .3rem; }
.pipeline p, .technology-grid p { font-size: 16px; }
.pipeline .dining-flow { grid-template-columns: repeat(auto-fit,minmax(4rem,1fr)); gap: .35rem; }
.dining-flow li { text-align: center; padding: .25rem; border: 1px solid #d9e1d7; border-radius: 5px; font-size: 16px; font-weight: 650; }
.technology-grid summary { cursor: pointer; font-size: 16px; margin-top: .35rem; }
.technology-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: .75rem; }
.technology-grid .panel { padding: 1rem; }
.technology-grid svg { color: #4d9773; margin-bottom: .25rem; }
.details-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
.formula { background: #eef4ea; border-radius: 6px; padding: .3rem .5rem; text-align: center; }
.references a { margin: .6rem 1rem 0 0; }
@media (max-width: 900px) { .technology-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } .pipeline ol { grid-template-columns: repeat(auto-fit, minmax(110px, 1fr)); } }
@media (max-width: 610px) { .technology-hero, .technology-grid { grid-template-columns: minmax(0, 1fr); } .technology-hero { gap: .9rem; } }
</style>
