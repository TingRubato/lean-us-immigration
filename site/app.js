// [INPUT]: Published AAO coverage and reasoning annotations.
// [OUTPUT]: Animated appeal flows, finding counts and PDF links.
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
async function start() {
  const response = await fetch('data.json')
  if (!response.ok) throw Error(response.status)
  dataset = await response.json()
  const {coverage, date, commit} = dataset
  const counts = coverage.previously_deferred.counts
  get('date').textContent = 'Snapshot · ' + date
  get('revision').textContent = commit.slice(0, 7) + ' ↗'
  get('revision').href = 'https://github.com/TingRubato/lean-us-immigration/commit/' + commit
  const checked = counts.negative_witness + counts.affirmative_witness
  element('strong', checked + ' previously deferred appeals', get('summary'))
  get('summary').append(' now support conditional Lean checks. Explore all ' + coverage.analyzed_appeals + ' analyzed appeals below.')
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
  choose(true)
  new ResizeObserver(layout).observe(canvas.parentElement)
  dialog.onclose = document.onvisibilitychange = () => draw(performance.now())
}
start().catch(error => {
  get('date').textContent = 'Findings unavailable'
  get('summary').textContent = 'Reload the page or open the source reports on GitHub.'
  console.error(error)
})
