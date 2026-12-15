// [INPUT]: Published AAO coverage, case narratives, annotations and Lean evaluations.
// [OUTPUT]: Case comparisons, animated appeal flows, finding counts and PDF links.
// [POS]: Pages explorer. [PROTOCOL]: Update this header on change, then check AGENTS.md
const get = id => document.getElementById(id)
const fields = {
  substantial_merit: 'Substantial merit', national_importance: 'National importance',
  well_positioned: 'Well positioned', balancing: 'Balancing'
}
const statuses = {
  established: ['Established', '#66e2be'],
  not_established: ['Not established', '#ff9276'],
  reserved: ['Reserved', '#b4a0ff'],
  unresolved: ['Unresolved', '#667995']
}
const groups = {
  negative_witness: ['Element not established', '#ff9378', 'At least one element was expressly unestablished. Lean checks the consequence of insufficient evidence for that element.'],
  affirmative_witness: ['All three prongs met', '#60e9bf', 'All four elements were coded as established. The Lean check separately assumes EB-2 eligibility.'],
  affirmative_only: ['Partial findings', '#64c5ff', 'Some elements were established. The remaining elements lack a complete assessment.'],
  reserved_only: ['Issues reserved', '#b59bff', 'AAO expressly reserved an issue. No affirmative or negative element was captured.'],
  ambiguous_only: ['Ambiguous wording', '#f7c565', 'The extractor found competing language or could not attribute a statement to the current AAO decision.'],
  no_finding: ['No match', '#93aaca', 'The extractor found no supported phrase. The original decision may contain additional reasoning.']
}
const canvas = document.querySelector('canvas')
const dialog = document.querySelector('dialog')
const context = canvas.getContext('2d')
let dataset, selected, active, frame, strands = []
let elapsed = 0, previousTime = 0
let moving = !matchMedia('(prefers-reduced-motion: reduce)').matches

function element(tag, text, parent) {
  const node = document.createElement(tag)
  node.textContent = text
  parent.append(node)
  return node
}

function inspect(title, description, rows) {
  get('title').textContent = title + ' · ' + rows.length
  get('description').textContent = description
  const list = get('documents')
  list.replaceChildren()
  for (const row of rows) {
    const article = element('article', '', list)
    const url = dataset.pdfBase + row.document.slice(5, 9) + '/' + row.document
    const story = dataset.cases[row.document]
    if (story) {
      const read = element('button', story.title + ' →', article)
      read.className = 'readCase'
      read.onclick = () => {
        dialog.close()
        location.hash = row.document
        showDocument(row.document)
      }
    }
    element('a', row.document + ' ↗', article).href = url
    for (const [key, finding] of Object.entries(row.findings)) {
      if (!finding) continue
      const line = element('div', fields[key] + ' · ' + statuses[finding.status][0] + ' · ', article)
      element('a', 'p. ' + finding.page, line).href = url + '#page=' + finding.page
    }
    for (const note of row.ambiguous) {
      const line = element('div', fields[note.prong] + ' · ' + note.reason.replaceAll('_', ' ') + ' · ', article)
      element('a', 'p. ' + note.page, line).href = url + '#page=' + note.page
    }
  }
  list.scrollTop = 0
  dialog.showModal()
}

function draw(time = 0) {
  cancelAnimationFrame(frame)
  if (moving && previousTime) elapsed += Math.min(50, Math.max(0, time - previousTime))
  previousTime = time
  context.clearRect(0, 0, canvas.width, canvas.height)
  for (const strand of strands) {
    const {x, y, end, target, key, seed} = strand
    const span = end - x
    const muted = active && active !== key
    context.strokeStyle = (groups[key] ?? statuses[key])[1]
    context.globalAlpha = muted ? .05 : active ? .67 : .32
    context.beginPath()
    context.moveTo(x, y)
    context.bezierCurveTo(x + span * .44, y, x + span * .54, target, end, target)
    context.stroke()
    const t = (seed + elapsed / 7400) % 1
    const p = 1 - t
    const dx = 3 * p * p * t * .44 + 3 * p * t * t * .54 + t ** 3
    const dy = t * t * (3 - 2 * t)
    context.globalAlpha = muted ? .06 : .95
    context.fillStyle = (groups[key] ?? statuses[key])[1]
    context.beginPath()
    context.arc(x + span * dx, y + (target - y) * dy, active === key ? 1.85 : 1.2, 0, Math.PI * 2)
    context.fill()
  }
  if (moving && !dialog.open && !document.hidden) frame = requestAnimationFrame(draw)
}

function layout() {
  const rect = canvas.getBoundingClientRect()
  const scale = Math.min(devicePixelRatio, 2)
  canvas.width = rect.width * scale
  canvas.height = rect.height * scale
  context.setTransform(scale, 0, 0, scale, 0, 0)
  context.lineWidth = .65
  strands = []
  const start = document.querySelector('.source').getBoundingClientRect().right - rect.left + 5
  const total = selected.length
  for (const button of get('groups').children) {
    const bounds = button.getBoundingClientRect()
    const count = Number(button.dataset.count)
    for (let i = 0; i < count; i++) {
      const index = strands.length
      const spread = Math.min(40, 8 + count * .24)
      strands.push({
        key: button.dataset.key, x: start, end: bounds.left - rect.left - 5,
        y: rect.height / 2 + (index / total - .5) * rect.height * .46,
        target: bounds.top - rect.top + bounds.height / 2 + ((i + .5) / count - .5) * spread,
        seed: (index * .618033989) % 1
      })
    }
  }
  draw(performance.now())
}

function choose(deferred) {
  const previous = dataset.coverage.previously_deferred.by_document
  selected = deferred ? dataset.records.filter(r => previous[r.document]) : dataset.records
  get('deferred').setAttribute('aria-pressed', deferred)
  get('all').setAttribute('aria-pressed', !deferred)
  get('total').textContent = selected.length
  get('scope').textContent = selected.length + (deferred ? ' previously deferred appeals' : ' total appeals')
  get('element').hidden = deferred
  const fieldKey = get('element').value
  const buckets = deferred ? groups : statuses
  get('groups').replaceChildren()
  active = null
  for (const [key, [label, color, description]] of Object.entries(buckets)) {
    const rows = selected.filter(r => deferred ? previous[r.document] === key :
      (r.findings[fieldKey]?.status ?? 'unresolved') === key)
    const button = element('button', label, get('groups'))
    button.className = 'group'
    button.style.setProperty('--color', color)
    button.dataset.key = key
    button.dataset.count = rows.length
    element('b', rows.length, button)
    button.onclick = () => inspect(label, description ?? fields[fieldKey] + ' across all analyzed appeals.', rows)
    button.onmouseenter = button.onfocus = () => { active = key; draw(performance.now()) }
    button.onmouseleave = button.onblur = () => { active = null; draw(performance.now()) }
  }
  document.querySelector('.caption').textContent =
    'Each strand represents one appeal. Select a group to inspect decisions and PDF citations.'
  get('fields').replaceChildren()
  for (const [field, label] of Object.entries(fields)) {
    const button = element('button', label, get('fields'))
    button.className = 'field'
    const bar = element('span', '', button)
    bar.className = 'bar'
    const counts = []
    const rows = []
    for (const [status, [name, color]] of Object.entries(statuses)) {
      const matches = selected.filter(r => (r.findings[field]?.status ?? 'unresolved') === status)
      counts.push(name + ' ' + matches.length)
      rows.push(...matches)
      if (!matches.length) continue
      const segment = element('i', '', bar)
      segment.style.flex = matches.length
      segment.style.setProperty('--color', color)
    }
    button.title = counts.join(' · ')
    button.setAttribute('aria-label', label + ', ' + button.title)
    button.onclick = () => inspect(label, button.title, rows)
  }
  layout()
}

function motionLabel() {
  get('motion').textContent = moving ? 'Ⅱ  Pause' : '▷  Play'
}

function chicagoTime(value) {
  const instant = new Date(value)
  if (Number.isNaN(instant.getTime())) return null
  return new Intl.DateTimeFormat('en-US', {
    dateStyle: 'medium', timeStyle: 'short', timeZone: 'America/Chicago'
  }).format(instant)
}

function activityFact(label, value) {
  const fact = element('div', '', get('activityFacts'))
  element('span', label, fact)
  element('strong', value, fact)
}

function setupActivity() {
  const activity = dataset.activity
  if (!activity || typeof activity !== 'object') return
  const aaoTime = chicagoTime(activity.aaoAt)
  const policyTime = chicagoTime(activity.policyAt)
  if (!aaoTime || !policyTime || !Number.isInteger(activity.total) || !Number.isInteger(activity.added) ||
      !Number.isInteger(activity.pending) || !Number.isInteger(activity.sources)) return
  const oldest = Math.min(new Date(activity.aaoAt).getTime(), new Date(activity.policyAt).getTime())
  const stale = Date.now() - oldest >= 24 * 60 * 60 * 1000
  const status = get('activityStatus')
  status.textContent = stale ? 'Collection needs review' : 'Collection current'
  status.dataset.state = stale ? 'stale' : 'current'
  activityFact('AAO register', activity.total.toLocaleString('en-US') + ' decisions · +' + activity.added + ' last run')
  activityFact('Last AAO scan', aaoTime)
  activityFact('Policy sources', activity.sources + ' checked')
  activityFact('Last policy scan', policyTime)
  get('activity').hidden = false
  const content = get('activityContent')
  const week = activity.week && typeof activity.week === 'object' ? activity.week : {}
  const digest = element('p', '', content)
  const period = typeof week.start === 'string' ? ' since ' + week.start : ''
  digest.textContent = `${Number.isInteger(week.new) ? week.new : 0} AAO decisions collected (including historical imports)${period}. ` +
    `${Number.isInteger(week.analyzed) ? week.analyzed : 0} merits appeals analyzed. ` +
    `${activity.pending} decisions outside the case study sample await review.`
  element('p', 'These machine-coded counts include pending imports. The case studies below use the published sample.', content)
  element('a', 'Download weekly digest ↓', content).href = 'weekly.md'
  for (const [key, counts] of Object.entries(week.findings || {})) {
    element('p', fields[key] + ' · ' + counts.established + ' established · ' +
      counts.not_established + ' not established · ' + counts.reserved + ' reserved · ' +
      counts.unresolved + ' unresolved', content)
  }
  if (!week.changes?.length) element('p', 'No file changes detected in available USCIS and DOJ receipts.', content)
  if (Array.isArray(week.changes) && week.changes.length) {
    const changes = element('p', 'Source files changed, pending review · ' + week.changes.join(', '), content)
    changes.className = 'activityText'
  }
  if (Array.isArray(activity.decisions) && activity.decisions.length) {
    const recent = element('div', '', content)
    recent.className = 'activityList'
    element('strong', 'Recent imports · decision dates', recent)
    for (const decision of activity.decisions) {
      if (!decision || typeof decision.document !== 'string' || typeof decision.date !== 'string') continue
      const item = element('a', decision.document + ' · ' + decision.date + ' · ' + decision.order + ' ↗', recent)
      item.href = dataset.pdfBase + decision.date.slice(0, 4) + '/' + decision.document
    }
  }
  if (Array.isArray(activity.reviews) && activity.reviews.length) {
    const reviews = element('div', '', content)
    reviews.className = 'activityList'
    element('strong', 'Pending review', reviews)
    for (const review of activity.reviews) {
      if (!review || typeof review.url !== 'string' || typeof review.title !== 'string') continue
      const item = element('a', review.title + ' ↗', reviews)
      item.href = review.url
    }
  }
}

async function start() {
  const response = await fetch('data.json')
  if (!response.ok) throw Error(response.status)
  dataset = await response.json()
  const {date, commit} = dataset
  get('date').textContent = 'Case studies · ' + date
  get('revision').textContent = commit.slice(0, 7) + ' ↗'
  get('revision').href = 'https://github.com/TingRubato/lean-us-immigration/commit/' + commit
  element('strong', 'What do citations actually show?', get('summary'))
  get('summary').append(' In one appeal, citations corroborated a physician’s contributions. In another, 122 of 123 citations were to a paper on conductive wood, far from the proposed drug research.')
  for (const [name, color] of Object.values(statuses)) {
    element('span', name, get('legend')).style.setProperty('--color', color)
  }
  get('explorer').hidden = false
  for (const [key, label] of Object.entries(fields)) {
    element('option', label, get('element')).value = key
  }
  get('element').value = 'national_importance'
  get('element').onchange = () => choose(false)
  get('all').onclick = () => choose(false)
  get('deferred').onclick = () => choose(true)
  get('motion').onclick = () => { moving = !moving; motionLabel(); draw(performance.now()) }
  motionLabel()
  setupFindings()
  setupActivity()
  setupCases()
  choose(true)
  new ResizeObserver(layout).observe(canvas.parentElement)
  dialog.onclose = document.onvisibilitychange = () => draw(performance.now())
}
start().catch(error => {
  get('date').textContent = 'Findings unavailable'
  get('summary').textContent = 'Reload the page or open the source reports on GitHub.'
  console.error(error)
})

const stories = [
  {
    topic: 'Merit & importance',
    pattern: 'Merit established, importance unproven',
    title: 'A worthwhile project can still leave national importance unresolved.',
    matches: f => f.substantial_merit?.status === 'established' && f.national_importance?.status === 'not_established',
    text: 'The AAO accepted substantial merit but found insufficient evidence of national importance in these coded appeals. The first prong requires both findings.',
    sources: [['DEC292022_01', 3, 'Merit accepted, importance unproven']],
    preset: 'suuu'
  },
  {
    topic: 'Support letters',
    pattern: 'Importance unproven, both later prongs reserved',
    title: 'What did the letters say about the proposed work?',
    matches: f => f.national_importance?.status === 'not_established' &&
      f.well_positioned?.status === 'reserved' && f.balancing?.status === 'reserved',
    text: 'In the biomarker appeal, letters explained how the research could improve diagnosis. In the clinical-trial appeal, they focused on past research. AAO found national importance unproven in the latter and reserved both later prongs.',
    sources: [['DEC172024_04', 2, 'Biomarkers · expected impact'], ['NOV092026_03', 4, 'Clinical trials · past work']],
    preset: 'uuuu'
  },
  {
    topic: 'Positioning',
    pattern: 'Positioning unproven, balancing reserved',
    title: 'Can the petitioner advance the proposed work?',
    matches: f => f.well_positioned?.status === 'not_established' && f.balancing?.status === 'reserved',
    text: 'In the November 2026 decision below, the project depended on use outside the petitioner’s organization. AAO questioned whether the petitioner could secure that use at filing and left the balancing question open.',
    sources: [['NOV192026_01', 4, 'Positioning analysis'], ['NOV192026_01', 6, 'Outside use and reservation']],
    preset: 'ssuu'
  },
  {
    topic: 'Discretion',
    pattern: 'All four elements established',
    title: 'What follows when all three prongs are met?',
    matches: f => Object.values(f).every(v => v?.status === 'established'),
    text: 'The biomarker appeal contains affirmative findings on all four elements. Lean still requires the separate EB-2 premise. Even when the framework holds, the model permits a discretionary denial.',
    sources: [['DEC172024_04', 3, 'Biomarkers · balancing and order']],
    preset: 'ssss'
  }
]

function setupFindings() {
  get('insights').hidden = false
  for (const name of Object.values(fields)) {
    const label = element('label', name, get('premises'))
    const select = element('select', '', label)
    for (const [value, text] of [['s','Satisfied'], ['u','Unknown'], ['n','Not satisfied']]) {
      element('option', text, select).value = value
    }
    select.onchange = renderProof
  }
  get('premises').insertBefore(get('first'), get('premises').children[2])
  get('base').querySelector('input').onchange = renderProof
  for (const story of stories) {
    const button = element('button', story.topic, document.querySelector('.topics'))
    button.onclick = () => {
      for (const tab of button.parentElement.children) tab.setAttribute('aria-pressed', tab === button)
      get('headline').textContent = story.title
      get('finding').textContent = story.text
      const matches = dataset.records.filter(row => story.matches(row.findings))
      get('sample').textContent = matches.length + ' appeals · ' + story.pattern + ' →'
      get('sample').onclick = () => inspect(story.pattern, 'Machine-coded pattern across ' +
        dataset.records.length + ' appeals. Open the linked PDF pages to review the language.', matches)
      get('sources').replaceChildren()
      for (const [id, page, text] of story.sources) {
        const link = element('a', text + ' · p. ' + page + ' ↗', get('sources'))
        link.href = dataset.pdfBase + id.slice(5, 9) + '/' + id + 'B5203.pdf#page=' + page
      }
      get('reset').onclick = () => {
        document.querySelectorAll('#premises select').forEach((input, i) => { input.value = story.preset[i] })
        get('base').querySelector('input').checked = true
        renderProof()
      }
      get('reset').click()
    }
  }
  document.querySelector('.topics button').click()
}

function renderProof() {
  const values = Array.from(document.querySelectorAll('#premises select'), input => {
    input.parentElement.dataset.state = input.value
    return input.value
  })
  const evaluation = dataset.leanCases[values.join('')]
  const base = get('base').querySelector('input').checked
  for (const [id, name] of [['first','Prong 1 · merit AND importance'], ['prongs','All three prongs']]) {
    get(id).dataset.state = evaluation[id] ? 's' : 'u'
    get(id).textContent = name + (evaluation[id] ? '  ✓ Met' : '  ·  Not established')
  }
  const met = evaluation.prongs && base
  get('result').dataset.state = met ? 's' : 'u'
  get('result').textContent = met ? 'Framework met · discretion remains' :
    evaluation.prongs ? 'Framework requires EB-2 eligibility' : 'Framework not established'
  let theorem = 'first_required'
  if (evaluation.prongs) theorem = base ? 'framework_allows_denial' : 'prongs_cannot_replace_base'
  else if (evaluation.first) theorem = values[2] === 's' ? 'third_required' : 'second_required'
  else if (values[1] === 'u') theorem = 'unresolved_importance'
  else if (values[0] === 's') theorem = 'merit_alone'
  const source = dataset.theorems[theorem]
  document.querySelector('#proof summary').textContent = 'Lean theorem · ' + theorem
  get('code').textContent = source.code
  get('theorem').href = 'https://github.com/TingRubato/lean-us-immigration/blob/' +
    dataset.commit + '/USImmigration/NIW.lean#L' + source.line
}

function showDocument(name) {
  if (!Object.hasOwn(dataset.cases, name)) return
  const card = get('pair').querySelector('[data-group="' + dataset.cases[name].status + '"]')
  const select = card.querySelector('select')
  select.value = name
  select.onchange()
  card.scrollIntoView({block: 'start'})
  select.focus({preventScroll: true})
}

function caseColumn(status, preferred) {
  const entries = Object.entries(dataset.cases).filter(([, story]) => story.status === status)
  entries.sort(([left, a], [right, b]) =>
    Number(right === preferred) - Number(left === preferred) || a.title.localeCompare(b.title, 'en'))
  const card = element('div', '', get('pair'))
  card.dataset.group = status
  card.style.setProperty('--tone', statuses[status][1])
  const heading = element('div', '', card)
  heading.className = 'caseHeading'
  const label = statuses[status][0]
  element('strong', label, heading)
  const controls = element('div', '', heading)
  const previous = element('button', '←', controls)
  const index = element('span', '', controls)
  const next = element('button', '→', controls)
  const select = element('select', '', card)
  select.setAttribute('aria-label', label + ' cases')
  for (const [name, story] of entries) element('option', story.title, select).value = name
  const content = element('div', '', card)
  content.setAttribute('aria-live', 'polite')
  select.onchange = (updateLink = true) => {
    const name = select.value
    if (updateLink) history.replaceState(null, "", "#" + name)
    const story = dataset.cases[name]
    const url = dataset.pdfBase + story.date.slice(0, 4) + '/' + name
    content.replaceChildren()
    heading.firstChild.textContent = name === 'NOV022022_03B5203.pdf' ? 'Mixed · school not established' : label
    element('h3', story.title, content).className = 'mobileTitle'
    index.textContent = (select.selectedIndex + 1) + ' / ' + entries.length
    element('div', story.theme + '  ·  ' + story.date + '  ·  Appeal ' + story.order, content).className = 'caseMeta'
    for (const [field, title] of [['work', 'Proposed work'], ['evidence', 'Evidence submitted'], ['reasoning', 'How AAO weighed it']]) {
      element('h3', title, content)
      element('p', story[field], content)
    }
    const sources = element('div', 'Official PDF', content)
    sources.className = 'casePages'
    for (const page of story.pages) element('a', 'p. ' + page, sources).href = url + '#page=' + page
    element('a', 'Order ↗', sources).href = url + '#page=' + story.orderPage
    const link = element('a', 'Case link', sources)
    link.href = '#' + name
  }
  for (const [button, step] of [[previous, -1], [next, 1]]) {
    button.setAttribute('aria-label', (step === 1 ? 'Next' : 'Previous') + ' case · ' + label)
    button.onclick = () => {
      select.selectedIndex = (select.selectedIndex + step + entries.length) % entries.length
      select.onchange()
    }
  }
  select.onchange(false)
  return entries.length
}

function setupCases() {
  get('cases').hidden = false
  const positive = caseColumn('established', 'DEC172024_04B5203.pdf')
  const negative = caseColumn('not_established', 'JUN092026_01B5203.pdf')
  const total = dataset.records.length
  get('caseScope').textContent = `Of ${total} appeals, ${positive} were coded established and ${negative} not established on this question, including one split finding. The remaining ${total - positive - negative} had no definitive label. These non-precedent decisions cannot tell us the odds of approval.`
  window.addEventListener('hashchange', () => showDocument(location.hash.slice(1)))
  showDocument(location.hash.slice(1))
}
