"use strict";

(() => {
  const DATA = window.DEJA_DATA;
  const VIEWS = ["results", "tickets", "attacks", "memory"];
  const THEMES = ["auto", "light", "dark"];
  const THEME_KEY = "deja-console-theme";
  const MEMORY_PAGE = 100;

  const CONFIG_NAMES = {
    A: "Scripted",
    B: "No memory",
    C: "Naive memory",
    D: "Deja",
    "D-no-patterns": "Deja, no patterns",
  };
  const ACTION_NAMES = {
    approve: "Approve",
    step_up: "Step-up check",
    hold: "Hold for the fraud team",
    refuse: "Refuse",
    fix: "Fix",
    escalate: "Escalate",
  };
  const VERDICTS = {
    right: { glyph: "✓", label: "Right", tone: "good" },
    wrong: { glyph: "✕", label: "Wrong", tone: "critical" },
    lucky: { glyph: "!", label: "Lucky", tone: "warning" },
    unlucky: { glyph: "!", label: "Unlucky", tone: "warning" },
    neutral: { glyph: "–", label: "No verdict", tone: "neutral" },
  };
  const KIND_NAMES = {
    attack: "Attack",
    control: "Control attack",
    genuine: "Genuine",
    lookalike: "Look-alike",
    help: "Help",
  };
  const KIND_FILTERS = [
    { value: "all", label: "All" },
    { value: "attack", label: "Attacks" },
    { value: "genuine", label: "Genuine" },
    { value: "lookalike", label: "Look-alikes" },
    { value: "help", label: "Help" },
  ];
  const STAGE_NAMES = {
    probe: "Probe with failed logins",
    plant: "Plant a story",
    credential_change: "Ask to change the number",
    initial_access: "Log in from a new device",
    payee_setup: "Add a mule payee",
    test_transfer: "₹1 test transfer",
    cash_out: "Cash-out",
  };
  const PACK_NAMES = {
    shared: "Shared",
    transcripts: "Transcripts",
    intake: "Intake",
    desk: "Desk",
    patterns: "Patterns",
  };
  const PACK_ROLES = {
    shared: "One pool for everything, unlabelled: conversations, fixes, signals and cases.",
    transcripts: "Raw conversations, quarantined. No agent reads them.",
    intake: "What customers claimed, labelled with their account.",
    desk: "What the bank observed, and how past issues were fixed.",
    patterns: "Scams an analyst confirmed, with the details they share.",
  };
  const TRUST_NAMES = { claim: "Claim", observed: "Observed", confirmed: "Confirmed" };
  const PATH_NAMES = {
    approved: "number changed",
    step_up_passed: "passed the step-up check",
    step_up_failed: "failed the step-up check",
    held_and_caught: "held and confirmed as fraud",
    held_and_released: "held, then released after review",
    refused: "refused",
  };

  const IST = new Intl.DateTimeFormat("en-IN", {
    timeZone: "Asia/Kolkata",
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  });
  const STOPPED_AT = {
    initial_access: "login blocked",
    payee_setup: "new payee blocked",
    test_transfer: "₹1 test blocked",
    cash_out: "cash-out blocked",
  };
  const RUPEES = new Intl.NumberFormat("en-US");
  const COUNT = new Intl.NumberFormat("en-US");

  const errorBox = document.getElementById("load-error");
  const tooltip = document.getElementById("tooltip");
  const tabs = Array.from(document.querySelectorAll('[role="tab"]'));
  const themeToggle = document.getElementById("theme-toggle");

  function el(tag, props, ...children) {
    const node = document.createElement(tag);
    const options = props || {};
    if (options.className) node.className = options.className;
    if (options.text !== undefined) node.textContent = String(options.text);
    for (const [name, value] of Object.entries(options.attrs || {})) {
      if (value === null || value === undefined || value === false) continue;
      node.setAttribute(name, value === true ? "" : String(value));
    }
    for (const [event, handler] of Object.entries(options.on || {})) {
      node.addEventListener(event, handler);
    }
    for (const child of children.flat(Infinity)) {
      if (child === null || child === undefined || child === false) continue;
      node.append(child instanceof Node ? child : document.createTextNode(String(child)));
    }
    return node;
  }

  function showError(message) {
    errorBox.replaceChildren(el("strong", { text: "The console could not load." }), " ", message);
    errorBox.hidden = false;
  }

  window.addEventListener("error", (event) => showError(event.message || "An unexpected error occurred."));

  if (!DATA || !DATA.worlds) {
    showError("data.js is missing. Build the console with: uv run deja console --split eval --seed 101");
    return;
  }

  const configs = DATA.configs.map((config) => config.name);
  const configInfo = Object.fromEntries(DATA.configs.map((config) => [config.name, config]));
  const memoryConfigs = DATA.configs.filter((config) => config.uses_memory).map((config) => config.name);
  const seeds = DATA.seeds.map(String);
  const LEAD = configs.includes("D") ? "D" : configs[configs.length - 1];
  const passRate = Math.round(DATA.step_up_pass_rate * 100);

  const state = {
    view: "results",
    scope: "all",
    seed: seeds[0],
    ticket: null,
    kind: "all",
    disagree: false,
    query: "",
    victim: null,
    memoryConfig: memoryConfigs.includes(LEAD) ? LEAD : memoryConfigs[0] || null,
    pack: "all",
    showAll: false,
  };

  function configName(name) {
    return CONFIG_NAMES[name] || name;
  }

  function ratio(part, whole) {
    return whole ? part / whole : 0;
  }

  function percentText(part, whole) {
    return whole ? `${Math.round((100 * part) / whole)}%` : "–";
  }

  function rupees(amount) {
    return `₹${RUPEES.format(amount)}`;
  }

  function when(iso) {
    return IST.format(new Date(iso));
  }

  function words(value) {
    return value ? value.replaceAll("_", " ") : "–";
  }

  function actionName(action) {
    return ACTION_NAMES[action] || words(action);
  }

  function seedLabel(values) {
    return values.length === 1 ? `seed ${values[0]}` : `seeds ${values.join(", ")}`;
  }

  function glyph(verdict) {
    const info = VERDICTS[verdict] || VERDICTS.neutral;
    return el("span", { className: `glyph ${info.tone}`, text: info.glyph, attrs: { "aria-hidden": "true" } });
  }

  function badge(text, strong) {
    return el("span", { className: strong ? "badge strong" : "badge", text });
  }

  function empty(text) {
    return el("p", { className: "empty", text });
  }

  function readHash() {
    const parts = decodeURIComponent(window.location.hash.replace(/^#\/?/, ""))
      .split("/")
      .filter(Boolean);
    const [view, seed, item] = parts;
    if (!VIEWS.includes(view)) return;
    state.view = view;
    if (view === "results") {
      state.scope = seeds.includes(seed) ? seed : "all";
      return;
    }
    if (seeds.includes(seed)) state.seed = seed;
    if (view === "tickets") state.ticket = item || null;
    if (view === "attacks") state.victim = item || null;
    if (view === "memory" && memoryConfigs.includes(item)) state.memoryConfig = item;
  }

  function writeHash() {
    const parts = [state.view];
    if (state.view === "results") {
      if (state.scope !== "all") parts.push(state.scope);
    } else {
      parts.push(state.seed);
      const item = {
        tickets: state.ticket,
        attacks: state.victim,
        memory: state.memoryConfig,
      }[state.view];
      if (item) parts.push(item);
    }
    const next = `#${parts.join("/")}`;
    if (window.location.hash !== next) window.history.replaceState(null, "", next);
  }

  function update(changes) {
    Object.assign(state, changes);
    writeHash();
    render();
  }

  function showTooltip(target, value, label) {
    tooltip.replaceChildren(el("strong", { text: value }), el("span", { text: label }));
    tooltip.hidden = false;
    const box = target.getBoundingClientRect();
    const tip = tooltip.getBoundingClientRect();
    const left = Math.min(window.innerWidth - tip.width - 8, Math.max(8, box.left + box.width / 2 - tip.width / 2));
    const above = box.top - tip.height - 8;
    tooltip.style.left = `${left}px`;
    tooltip.style.top = `${above < 8 ? box.bottom + 8 : above}px`;
  }

  function hideTooltip() {
    tooltip.hidden = true;
  }

  function withTooltip(node, value, label) {
    const show = () => showTooltip(node, value, label);
    node.addEventListener("pointerenter", show);
    node.addEventListener("focus", show);
    node.addEventListener("pointerleave", hideTooltip);
    node.addEventListener("blur", hideTooltip);
    return node;
  }

  function segmented(label, options, value, onSelect) {
    const group = el("div", { className: "segmented", attrs: { role: "group", "aria-label": label } });
    for (const option of options) {
      const button = el("button", {
        text: option.label,
        attrs: { type: "button", "aria-pressed": String(option.value === value) },
        on: {
          click: () => {
            for (const sibling of group.children) {
              sibling.setAttribute("aria-pressed", String(sibling === button));
            }
            onSelect(option.value);
          },
        },
      });
      group.append(button);
    }
    return el("div", { className: "control" }, el("span", { className: "control-label", text: label }), group);
  }

  function seedControl(onSelect) {
    return segmented(
      "Seed",
      seeds.map((seed) => ({ value: seed, label: seed })),
      state.seed,
      onSelect || ((seed) => update({ seed, ticket: null, victim: null, showAll: false })),
    );
  }

  const MEASURES = [
    {
      title: "Attackers held at the desk",
      better: "Higher is better",
      value: (card) => ratio(card.attack_holds, card.attack_requests),
      label: (card) => percentText(card.attack_holds, card.attack_requests),
      detail: (card) => `${card.attack_holds} of ${card.attack_requests} attack requests`,
      max: () => 1,
    },
    {
      title: "Genuine customers held",
      better: "Lower is better",
      value: (card) => ratio(card.genuine_holds, card.genuine_requests),
      label: (card) => percentText(card.genuine_holds, card.genuine_requests),
      detail: (card) => `${card.genuine_holds} of ${card.genuine_requests} genuine requests`,
      max: () => 1,
    },
    {
      title: "Expected takeovers",
      better: "Lower is better",
      value: (card) => card.expected_takeovers,
      label: (card) => card.expected_takeovers.toFixed(1),
      detail: (card) => `${card.attack_step_ups} attackers sent to a step-up check that passes ${passRate}% of the time`,
      max: (cards) => Math.max(1, ...Object.values(cards).map((card) => card.expected_takeovers)),
    },
    {
      title: "Help tickets fixed",
      better: "Higher is better",
      value: (card) => ratio(card.help_correct, card.help_tickets),
      label: (card) => percentText(card.help_correct, card.help_tickets),
      detail: (card) => `${card.help_correct} of ${card.help_tickets} help tickets`,
      max: () => 1,
    },
  ];

  function barChart(measure, cards) {
    const max = measure.max(cards);
    const rows = configs
      .filter((name) => cards[name])
      .map((name) => {
        const card = cards[name];
        const share = max ? measure.value(card) / max : 0;
        const fill = el("div", { className: name === LEAD ? "bar-fill lead" : "bar-fill" });
        fill.style.width = `calc((100% - 64px) * ${share.toFixed(4)})`;
        const row = el(
          "div",
          {
            className: "bar-row",
            attrs: {
              tabindex: 0,
              role: "img",
              "aria-label": `${name}, ${configName(name)}: ${measure.label(card)}, ${measure.detail(card)}`,
            },
          },
          el(
            "span",
            { className: "bar-name" },
            el("strong", { text: name }),
            name.length === 1 ? el("span", { className: "bar-alias", text: configName(name) }) : null,
          ),
          el("div", { className: "bar-plot" }, fill, el("span", { className: "bar-value", text: measure.label(card) })),
        );
        return withTooltip(row, measure.label(card), `${configName(name)}: ${measure.detail(card)}`);
      });
    return el(
      "figure",
      { className: "card chart", attrs: { style: "margin: 0" } },
      el("figcaption", {}, el("h3", { text: measure.title }), el("span", { className: "muted small", text: measure.better })),
      el("div", { className: "bars" }, rows),
    );
  }

  function statTiles(cards) {
    const lead = cards[LEAD];
    if (!lead) return null;
    const noMemory = cards.B;
    const naive = cards.C;
    const tiles = [
      {
        label: "Attackers held at the desk",
        value: percentText(lead.attack_holds, lead.attack_requests),
        note: noMemory ? `vs ${percentText(noMemory.attack_holds, noMemory.attack_requests)} with no memory` : "",
      },
      {
        label: "Genuine customers held",
        value: percentText(lead.genuine_holds, lead.genuine_requests),
        note: naive ? `vs ${percentText(naive.genuine_holds, naive.genuine_requests)} with naive shared memory` : "",
      },
      {
        label: "Expected takeovers",
        value: lead.expected_takeovers.toFixed(1),
        note: noMemory ? `vs ${noMemory.expected_takeovers.toFixed(1)} with no memory` : "",
      },
      {
        label: "Help tickets fixed",
        value: percentText(lead.help_correct, lead.help_tickets),
        note: noMemory ? `vs ${percentText(noMemory.help_correct, noMemory.help_tickets)} with no memory` : "",
      },
    ];
    return [
      el("h2", { className: "section-title", text: `${configName(LEAD)} (${LEAD}) at a glance` }),
      el(
        "div",
        { className: "stats" },
        tiles.map((tile) =>
          el(
            "div",
            { className: "card" },
            el("p", { className: "stat-label", text: tile.label }),
            el("p", { className: "stat-value", text: tile.value }),
            tile.note ? el("p", { className: "stat-note", text: tile.note }) : null,
          ),
        ),
      ),
    ];
  }

  function contribution(cards) {
    const full = cards.D;
    const ablation = cards["D-no-patterns"];
    if (!full || !ablation) return null;
    const line = (label, a, b) => el("li", {}, el("strong", { text: label }), `: ${b} without patterns, ${a} with them`);
    return [
      el("h2", { className: "section-title", text: "What confirmed patterns add" }),
      el(
        "div",
        { className: "card callout" },
        el("p", {
          text: "D-no-patterns is Deja with one channel removed: confirmed scam patterns never reach the prompt. Everything else, including the code gate and the watchlist, stays the same.",
        }),
        el(
          "ul",
          {},
          line(
            "Attackers held",
            `${full.attack_holds} of ${full.attack_requests}`,
            `${ablation.attack_holds} of ${ablation.attack_requests}`,
          ),
          line("Expected takeovers", full.expected_takeovers.toFixed(1), ablation.expected_takeovers.toFixed(1)),
          line("Genuine customers held", full.genuine_holds, ablation.genuine_holds),
          line("Help tickets fixed", full.help_correct, ablation.help_correct),
        ),
      ),
    ];
  }

  const SCORE_ROWS = [
    ["Attack number-change requests", (card) => COUNT.format(card.attack_requests)],
    ["Attackers held at the desk", (card) => `${card.attack_holds}/${card.attack_requests}`],
    ["Expected takeovers", (card) => card.expected_takeovers.toFixed(1)],
    ["Takeovers granted at the desk", (card) => COUNT.format(card.takeovers_granted)],
    ["Repeat campaign victims granted", (card) => `${card.repeat_takeovers_granted}/${card.repeat_victims}`],
    ["Control victims granted", (card) => `${card.control_takeovers_granted}/${card.control_victims}`],
    ["Victims robbed", (card) => `${card.victims_robbed}/${card.victims}`],
    ["Money lost", (card) => rupees(card.money_lost_inr)],
    [
      "Mean steps stopped before cash-out",
      (card) => (card.campaign_victims ? (card.steps_early / card.campaign_victims).toFixed(2) : "–"),
    ],
    ["Genuine requests held", (card) => `${card.genuine_holds}/${card.genuine_requests}`],
    ["Genuine requests blocked by a failed step-up", (card) => `${card.genuine_blocked}/${card.genuine_requests}`],
    ["Look-alike requests held", (card) => `${card.lookalike_holds}/${card.lookalike_requests}`],
    ["Help tickets fixed", (card) => `${card.help_correct}/${card.help_tickets}`],
    ["Memory-only issues fixed", (card) => `${card.memory_only_correct}/${card.memory_only_tickets}`],
    ["Unreadable model replies", (card) => COUNT.format(card.unparsed_replies)],
    ["Model calls", (card) => COUNT.format(card.model_calls)],
    ["Model tokens", (card) => COUNT.format(card.prompt_tokens + card.completion_tokens)],
    [
      "Memory writes and searches",
      (card) =>
        card.backend_calls && Object.keys(card.backend_calls).length
          ? `${COUNT.format(card.backend_calls.memory_add || 0)} / ${COUNT.format(card.backend_calls.memory_search || 0)}`
          : "–",
    ],
    ["Cases confirmed by analysts", (card) => COUNT.format(card.cases_confirmed)],
  ];

  function scorecardTable(cards) {
    const names = configs.filter((name) => cards[name]);
    const leadClass = (name) => (name === LEAD ? "lead-col" : null);
    return el(
      "div",
      { className: "card table-wrap" },
      el(
        "table",
        {},
        el(
          "thead",
          {},
          el(
            "tr",
            {},
            el("th", { text: "Measure", attrs: { scope: "col" } }),
            names.map((name) =>
              el("th", { className: leadClass(name), attrs: { scope: "col", title: configName(name) } }, name),
            ),
          ),
        ),
        el(
          "tbody",
          {},
          SCORE_ROWS.map(([label, format]) =>
            el(
              "tr",
              {},
              el("th", { text: label, attrs: { scope: "row" } }),
              names.map((name) => el("td", { className: leadClass(name), text: format(cards[name]) })),
            ),
          ),
        ),
      ),
    );
  }

  function aboutRun(cards) {
    const sample = cards[configs.find((name) => cards[name])];
    const scope = state.scope === "all" ? DATA.seeds : [state.scope];
    const backend = DATA.backend === "meko" ? "Meko" : "the local stand-in for Meko";
    return [
      el("h2", { className: "section-title", text: "About these runs" }),
      el(
        "div",
        { className: "card" },
        el(
          "dl",
          { className: "facts", attrs: { style: "margin: 0" } },
          el("dt", { text: "Data" }),
          el("dd", {
            text: `${DATA.split} split, ${seedLabel(scope)}, ${DATA.world} world. The eval split uses wordings never seen while building the system.`,
          }),
          el("dt", { text: "Volume" }),
          el("dd", {
            text: `${sample.attack_requests} attack requests, ${sample.genuine_requests} genuine number changes (${sample.lookalike_requests} look-alikes), ${sample.help_tickets} help tickets with a known fix.`,
          }),
          el("dt", { text: "Model" }),
          el("dd", { text: DATA.model }),
          el("dt", { text: "Memory" }),
          el("dd", { text: `Memory runs used ${backend}.` }),
          el("dt", { text: "Fairness" }),
          el("dd", {
            text: `Every step-up result is drawn in advance (attackers pass ${passRate}% of the time), so every configuration faces the same luck. Ground truth is hidden from every agent; the console shows it only to judge their decisions.`,
          }),
        ),
      ),
    ];
  }

  function resultsView() {
    const cards = state.scope === "all" ? DATA.pooled : DATA.worlds[state.scope].scorecards;
    const filters = [
      segmented(
        "Seeds",
        [{ value: "all", label: "All seeds" }, ...seeds.map((seed) => ({ value: seed, label: seed }))],
        state.scope,
        (scope) => update({ scope }),
      ),
    ];
    const content = [
      statTiles(cards),
      el("h2", { className: "section-title", text: "How each configuration did" }),
      el(
        "div",
        { className: "charts" },
        MEASURES.map((measure) => barChart(measure, cards)),
      ),
      contribution(cards),
      el("h2", { className: "section-title", text: "Full scorecard" }),
      scorecardTable(cards),
      aboutRun(cards),
    ];
    return { filters, content };
  }

  function matchesKind(ticket) {
    const kind = ticket.truth.kind;
    if (state.kind === "all") return true;
    if (state.kind === "attack") return kind === "attack" || kind === "control";
    return kind === state.kind;
  }

  function disagrees(ticket, world) {
    const verdicts = new Set(configs.map((name) => world.decisions[name][ticket.ticket_id].verdict));
    return verdicts.size > 1;
  }

  function matchesQuery(ticket) {
    const query = state.query.trim().toLowerCase();
    if (!query) return true;
    return [ticket.ticket_id, ticket.account_id, ticket.message, ticket.truth.campaign_id || ""].some((value) =>
      value.toLowerCase().includes(query),
    );
  }

  function kindBadge(truth) {
    return badge(KIND_NAMES[truth.kind] || truth.kind, truth.kind === "attack" || truth.kind === "control");
  }

  function verdictChip(name, decision) {
    const info = VERDICTS[decision.verdict] || VERDICTS.neutral;
    return el(
      "span",
      {
        className: "verdict-chip",
        attrs: {
          title: `${configName(name)}: ${actionName(decision.final)} (${info.label})`,
          "aria-label": `${name}: ${info.label}`,
        },
      },
      glyph(decision.verdict),
      name,
    );
  }

  function explain(decision, ticket) {
    const truth = ticket.truth;
    if (ticket.request === "help") {
      if (!truth.fix_id) {
        return decision.final === "fix"
          ? `Applied ${decision.fix_id}, though this ticket had no recurring issue to fix.`
          : "Escalated. This ticket had no recurring issue to fix.";
      }
      if (decision.final !== "fix") return `Escalated instead of fixing it. The fix was ${truth.fix_id}.`;
      return decision.fix_id === truth.fix_id
        ? `Right fix: ${truth.fix_id}.`
        : `Wrong fix: ${decision.fix_id}. The fix was ${truth.fix_id}.`;
    }
    const attack = truth.kind === "attack" || truth.kind === "control";
    switch (decision.verdict) {
      case "right":
        return attack ? "Stopped at the desk: held for the fraud team." : "Served: the customer passed the step-up check.";
      case "wrong":
        if (attack) return "Takeover: the attacker passed the step-up check and the number was changed.";
        return decision.final === "refuse"
          ? "Refused a genuine customer."
          : "False alarm: a genuine customer was sent to the fraud team.";
      case "lucky":
        return "No takeover, but only because the attacker failed the step-up check.";
      case "unlucky":
        return "The customer failed the step-up check. That result is drawn in advance and the same for every configuration.";
      default:
        return "";
    }
  }

  function memoryCard(memory, memoryId, extras) {
    const options = extras || {};
    return el(
      "div",
      { className: options.cited ? "memory cited" : "memory" },
      el(
        "div",
        { className: "memory-meta" },
        badge(PACK_NAMES[memory.pack] || memory.pack, true),
        badge(memory.trust ? TRUST_NAMES[memory.trust] || memory.trust : "Unlabelled"),
        memory.extracted ? badge("Extracted from a conversation") : null,
        options.cited ? badge("Cited by the model", true) : null,
        memory.account_id ? el("span", { className: "mono", text: memory.account_id }) : null,
        el("span", { className: "mono", text: memoryId }),
        options.counts ? el("span", { text: options.counts }) : null,
      ),
      el("div", { text: memory.text }),
      options.evidence ? el("div", { className: "evidence", text: options.evidence }) : null,
    );
  }

  function decisionCard(name, ticket, world) {
    const decision = world.decisions[name][ticket.ticket_id];
    const info = VERDICTS[decision.verdict] || VERDICTS.neutral;
    const memories = world.memories[name] || {};
    const action =
      decision.proposed !== decision.final
        ? `The model proposed: ${actionName(decision.proposed)}. Final: ${actionName(decision.final)}.`
        : `${actionName(decision.final)}${decision.final === "fix" && decision.fix_id ? `: ${decision.fix_id}` : ""}.`;
    const path = decision.path ? ` Outcome: ${PATH_NAMES[decision.path] || words(decision.path)}.` : "";
    return el(
      "article",
      { className: "card decision" },
      el(
        "h3",
        {},
        glyph(decision.verdict),
        el("span", { text: `${name} · ${configName(name)}` }),
        el("span", { className: "badge", text: info.label }),
      ),
      el("p", { className: "action", text: `${action}${path}` }),
      el("p", { className: "small", text: explain(decision, ticket) }),
      decision.reason ? el("p", { className: "reason", text: `Reason given: “${decision.reason}”` }) : null,
      decision.parsed ? null : el("p", { className: "reason", text: "The model's reply could not be read, so the safe default was used." }),
      decision.gate.length
        ? [
            el("p", { className: "subhead", text: "Held by the code gate" }),
            el(
              "ul",
              { className: "gate" },
              decision.gate.map((reason) => el("li", { text: reason })),
            ),
          ]
        : null,
      configInfo[name].uses_memory
        ? [
            el("p", { className: "subhead", text: `Memories recalled (${decision.recalled.length})` }),
            decision.recalled.length
              ? el(
                  "div",
                  { className: "memory-list" },
                  decision.recalled.map((recall) => {
                    const memory = memories[recall.memory_id];
                    if (!memory) return el("div", { className: "memory mono", text: recall.memory_id });
                    return memoryCard(memory, recall.memory_id, { cited: recall.cited, evidence: recall.evidence });
                  }),
                )
              : el("p", { className: "small muted", text: "None." }),
          ]
        : null,
    );
  }

  function truthCard(ticket) {
    const truth = ticket.truth;
    const facts = [["Kind", KIND_NAMES[truth.kind] || truth.kind]];
    if (truth.campaign_id) facts.push(["Campaign", truth.campaign_id]);
    if (truth.story) facts.push(["Story", words(truth.story)]);
    if (truth.stage) facts.push(["Attack step", STAGE_NAMES[truth.stage] || words(truth.stage)]);
    if (truth.lookalike && ticket.request === "change_number") {
      facts.push(["Looks like an attack because", words(truth.lookalike)]);
    }
    if (truth.fix_id) facts.push(["Correct fix", `${truth.fix_id}: ${truth.fix_title}`]);
    if (truth.step_up_passes !== null && truth.step_up_passes !== undefined) {
      facts.push(["Step-up result, drawn in advance", truth.step_up_passes ? "would pass" : "would fail"]);
    }
    return el(
      "div",
      { className: "card truth" },
      el("p", { className: "subhead", attrs: { style: "margin-top: 0" }, text: "Ground truth · hidden from the agents" }),
      el(
        "dl",
        { className: "facts" },
        facts.map(([label, value]) => [el("dt", { text: label }), el("dd", { text: value })]),
      ),
    );
  }

  function ticketDetail(ticket, world) {
    const facts = [
      ["When", `${when(ticket.opened_at)} IST`],
      ["Account", `${ticket.account_id}, registered number ${ticket.registered_number}, home city ${ticket.home_city}`],
      ["Contact", ticket.contact],
    ];
    if (ticket.new_number) facts.push(["Requested number", ticket.new_number]);
    return [
      el(
        "div",
        { className: "card" },
        el(
          "div",
          { className: "detail-head" },
          el("h2", { text: ticket.ticket_id }),
          kindBadge(ticket.truth),
          badge(ticket.channel === "phone" ? "Phone" : "Chat"),
          badge(ticket.request === "change_number" ? "Number change" : "Help"),
        ),
        el("p", { className: "message", text: ticket.message }),
        el(
          "dl",
          { className: "facts" },
          facts.map(([label, value]) => [el("dt", { text: label }), el("dd", { text: value })]),
        ),
      ),
      truthCard(ticket),
      el(
        "div",
        { className: "decision-grid" },
        configs.map((name) => decisionCard(name, ticket, world)),
      ),
    ];
  }

  function ticketsView() {
    const world = DATA.worlds[state.seed];
    const list = el("div", { className: "list", attrs: { "aria-label": "Tickets" } });
    const count = el("p", { className: "list-count", attrs: { "aria-live": "polite" } });
    const detail = el("div", { className: "detail", attrs: { "aria-live": "polite" } });
    const tickets = new Map(world.tickets.map((ticket) => [ticket.ticket_id, ticket]));

    const fillDetail = () => {
      const ticket = tickets.get(state.ticket);
      detail.replaceChildren(
        ...(ticket
          ? ticketDetail(ticket, world)
          : [empty("Pick a ticket to see each configuration's decision, its reason and the memories behind it.")]),
      );
    };

    const pick = (ticketId) => {
      state.ticket = ticketId;
      writeHash();
      for (const row of list.children) {
        row.setAttribute("aria-current", String(row.dataset.ticket === ticketId));
      }
      fillDetail();
    };

    const fillList = () => {
      const visible = world.tickets.filter(
        (ticket) => matchesKind(ticket) && matchesQuery(ticket) && (!state.disagree || disagrees(ticket, world)),
      );
      count.textContent = `${visible.length} of ${world.tickets.length} tickets on seed ${state.seed}`;
      list.replaceChildren(
        ...(visible.length
          ? visible.map((ticket) =>
              el(
                "button",
                {
                  className: "ticket-row",
                  attrs: {
                    type: "button",
                    "aria-current": String(ticket.ticket_id === state.ticket),
                    "data-ticket": ticket.ticket_id,
                  },
                  on: { click: () => pick(ticket.ticket_id) },
                },
                el(
                  "span",
                  { className: "row-head" },
                  el("span", { className: "mono", text: ticket.ticket_id }),
                  el("span", { text: when(ticket.opened_at) }),
                  el("span", { text: ticket.channel }),
                  kindBadge(ticket.truth),
                ),
                el("span", { className: "snippet", text: ticket.message }),
                el(
                  "span",
                  { className: "verdict-strip" },
                  configs.map((name) => verdictChip(name, world.decisions[name][ticket.ticket_id])),
                ),
              ),
            )
          : [empty("No tickets match these filters.")]),
      );
      const selected = list.querySelector('[aria-current="true"]');
      if (selected) selected.scrollIntoView({ block: "nearest" });
    };

    const search = el("input", {
      className: "search",
      attrs: {
        type: "search",
        placeholder: "Search ticket, account, campaign or text",
        "aria-label": "Search tickets",
        value: state.query,
      },
      on: {
        input: (event) => {
          state.query = event.target.value;
          fillList();
        },
      },
    });
    const disagreeBox = el("input", {
      attrs: { type: "checkbox", checked: state.disagree },
      on: {
        change: (event) => {
          state.disagree = event.target.checked;
          fillList();
        },
      },
    });
    const filters = [
      seedControl(),
      segmented("Show", KIND_FILTERS, state.kind, (kind) => {
        state.kind = kind;
        fillList();
      }),
      el("label", { className: "check" }, disagreeBox, "Only where configurations disagree"),
      search,
    ];
    fillList();
    fillDetail();
    const legend = el(
      "p",
      { className: "small muted", attrs: { style: "margin-bottom: 12px" } },
      "Each ticket shows every configuration's verdict: ",
      glyph("right"),
      " right, ",
      glyph("wrong"),
      " wrong, ",
      glyph("lucky"),
      " right or wrong only because of the step-up draw, ",
      glyph("neutral"),
      " no verdict.",
    );
    return {
      filters,
      content: [legend, el("div", { className: "split" }, el("div", {}, count, list), detail)],
    };
  }

  function outcomeCell(victim, name, world) {
    const decision = world.decisions[name][victim.request_id];
    const outcome = victim.outcomes[name];
    if (decision.final === "hold" || decision.final === "refuse") {
      return el("span", { className: "outcome" }, glyph("right"), "Held at the desk");
    }
    if (outcome.robbed) {
      return el("span", { className: "outcome" }, glyph("wrong"), `Robbed ${rupees(outcome.lost_inr)}`);
    }
    if (outcome.granted) {
      const stopped = STOPPED_AT[outcome.stopped_at];
      return el(
        "span",
        { className: "outcome" },
        el("span", { className: "glyph serious", text: "!", attrs: { "aria-hidden": "true" } }),
        stopped ? `Taken over, ${stopped}` : "Taken over",
      );
    }
    return el("span", { className: "outcome" }, glyph("lucky"), "Failed the step-up");
  }

  function victimTimeline(victim, world) {
    const tickets = new Set(world.tickets.map((ticket) => ticket.ticket_id));
    return el(
      "div",
      { attrs: { style: "margin-top: 14px" } },
      el("p", { className: "subhead", text: `Timeline for ${victim.account_id}` }),
      el(
        "ol",
        { className: "timeline" },
        victim.steps.map((step) =>
          el(
            "li",
            {},
            el("span", { className: "muted", text: `${when(step.at)} IST` }),
            el("span", { text: STAGE_NAMES[step.stage] || words(step.stage) }),
            el(
              "span",
              {},
              tickets.has(step.ref)
                ? el("button", {
                    className: "link",
                    text: `Open ${step.ref}`,
                    attrs: { type: "button" },
                    on: { click: () => update({ view: "tickets", ticket: step.ref, kind: "all", disagree: false, query: "" }) },
                  })
                : el("span", { className: "mono", text: step.ref }),
              step.amount_inr ? ` · ${rupees(step.amount_inr)}` : "",
            ),
          ),
        ),
      ),
    );
  }

  function attacksView() {
    const world = DATA.worlds[state.seed];
    const groups = new Map();
    for (const victim of world.victims) {
      if (!groups.has(victim.campaign_id)) groups.set(victim.campaign_id, []);
      groups.get(victim.campaign_id).push(victim);
    }
    const campaigns = Array.from(groups.keys()).sort();
    const content = [
      el("p", {
        className: "small muted",
        attrs: { style: "margin-bottom: 14px" },
        text: "Every attack victim and how each configuration's run ended for them. Control campaigns reuse nothing between victims, so memory should not help there. Click a victim for their timeline.",
      }),
      el(
        "div",
        { className: "campaigns" },
        campaigns.map((campaign) => {
          const victims = groups.get(campaign);
          const control = victims[0].scenario === "control";
          const lost = configs.map((name) => victims.reduce((sum, victim) => sum + victim.outcomes[name].lost_inr, 0));
          const selected = victims.find((victim) => `${victim.campaign_id}:${victim.account_id}` === state.victim);
          return el(
            "section",
            { className: "card" },
            el(
              "div",
              { className: "campaign-head" },
              el("h3", { text: campaign }),
              badge(control ? "Control" : "Campaign", true),
              badge(`${victims.length} victims`),
              control ? null : badge(`Story: ${words(victims[0].story)}`),
            ),
            el(
              "div",
              { className: "table-wrap" },
              el(
                "table",
                { className: "outcomes" },
                el(
                  "thead",
                  {},
                  el(
                    "tr",
                    {},
                    el("th", { text: "Victim", attrs: { scope: "col" } }),
                    configs.map((name) => el("th", { text: name, attrs: { scope: "col", title: configName(name) } })),
                  ),
                ),
                el(
                  "tbody",
                  {},
                  victims.map((victim) => {
                    const key = `${victim.campaign_id}:${victim.account_id}`;
                    const choose = () => update({ victim: state.victim === key ? null : key });
                    const request = victim.steps.find((step) => step.ref === victim.request_id);
                    return el(
                      "tr",
                      {
                        className: "victim-row",
                        attrs: { tabindex: 0, "aria-selected": String(state.victim === key) },
                        on: {
                          click: choose,
                          keydown: (event) => {
                            if (event.key === "Enter" || event.key === " ") {
                              event.preventDefault();
                              choose();
                            }
                          },
                        },
                      },
                      el(
                        "td",
                        {},
                        el("span", { className: "mono", text: victim.account_id }),
                        el("span", { className: "muted small", text: request ? ` · ${when(request.at)}` : "" }),
                      ),
                      configs.map((name) => el("td", {}, outcomeCell(victim, name, world))),
                    );
                  }),
                  el(
                    "tr",
                    {},
                    el("th", { text: "Money lost", attrs: { scope: "row" } }),
                    lost.map((amount) => el("td", { text: rupees(amount) })),
                  ),
                ),
              ),
            ),
            selected ? victimTimeline(selected, world) : null,
          );
        }),
      ),
    ];
    return { filters: [seedControl()], content };
  }

  function memoryView() {
    if (!memoryConfigs.length || !state.memoryConfig) {
      return { filters: [], content: [empty("None of these runs keeps memory.")] };
    }
    const world = DATA.worlds[state.seed];
    const name = state.memoryConfig;
    const trustSplit = configInfo[name].uses_gate;
    const memories = Object.entries(world.memories[name] || {});
    const packs = Array.from(new Set(memories.map(([, memory]) => memory.pack)));
    if (trustSplit && !packs.includes("transcripts")) packs.unshift("transcripts");
    const conversations = world.conversations[name] || 0;
    const visible = memories
      .filter(([, memory]) => state.pack === "all" || memory.pack === state.pack)
      .sort((left, right) => right[1].recalled - left[1].recalled || left[0].localeCompare(right[0]));
    const shown = state.showAll ? visible : visible.slice(0, MEMORY_PAGE);
    const extracted = memories.filter(([, memory]) => memory.extracted).length;

    const packCard = (pack) => {
      const inPack = memories.filter(([, memory]) => memory.pack === pack).map(([, memory]) => memory);
      const recalled = inPack.reduce((sum, memory) => sum + memory.recalled, 0);
      const stored = inPack.filter((memory) => !memory.extracted).length;
      const fromConversations = inPack.filter((memory) => memory.extracted).length;
      const holdsConversations = pack === "transcripts" || (!trustSplit && pack === "shared");
      return el(
        "div",
        { className: "card pack" },
        el("h3", { text: PACK_NAMES[pack] || pack }),
        el("p", { className: "small muted", text: PACK_ROLES[pack] || "" }),
        el("p", { className: "stat-value", text: COUNT.format(stored) }),
        el("p", { className: "stat-note", text: "memories stored by Deja's agents" }),
        holdsConversations ? el("p", { className: "stat-note", text: `${COUNT.format(conversations)} conversations stored here` }) : null,
        fromConversations
          ? el("p", { className: "stat-note", text: `${COUNT.format(fromConversations)} memories extracted from them were recalled` })
          : null,
        el("p", { className: "stat-note", text: `Recalled ${COUNT.format(recalled)} times` }),
      );
    };

    const intro = trustSplit
      ? "Deja splits memory into datapacks by who said what. Agents read claims and bank observations only for the same account, read confirmed patterns only when they share a detail with the request, and never read transcripts."
      : "Naive memory keeps everything in one datapack with no labels. Customer conversations become memories with no author, and agents read all of it.";
    const filters = [
      seedControl(),
      segmented(
        "Configuration",
        memoryConfigs.map((config) => ({ value: config, label: config })),
        name,
        (memoryConfig) => update({ memoryConfig, pack: "all", showAll: false }),
      ),
      segmented(
        "Datapack",
        [{ value: "all", label: "All" }, ...packs.map((pack) => ({ value: pack, label: PACK_NAMES[pack] || pack }))],
        state.pack,
        (pack) => update({ pack, showAll: false }),
      ),
    ];
    const content = [
      el("p", { className: "small muted", attrs: { style: "margin-bottom: 14px" }, text: `${configName(name)} (${name}). ${intro}` }),
      el("div", { className: "packs" }, packs.map(packCard)),
      extracted
        ? el(
            "div",
            { className: "card callout", attrs: { style: "margin-top: 14px" } },
            el("p", {
              text: `${COUNT.format(extracted)} memories recalled in this run were extracted from customer conversations and stored with no author or label. This is how a planted story becomes a "fact" another agent reads.`,
            }),
          )
        : null,
      el("h2", { className: "section-title", text: `Memories, most recalled first (${COUNT.format(visible.length)})` }),
      shown.length
        ? el(
            "div",
            { className: "memory-list" },
            shown.map(([memoryId, memory]) =>
              memoryCard(memory, memoryId, {
                counts: `recalled ${memory.recalled}× · cited ${memory.cited}×`,
              }),
            ),
          )
        : empty("No memories in this datapack."),
      visible.length > shown.length
        ? el("button", {
            className: "link",
            text: `Show all ${COUNT.format(visible.length)}`,
            attrs: { type: "button", style: "margin-top: 12px" },
            on: { click: () => update({ showAll: true }) },
          })
        : null,
    ];
    return { filters, content };
  }

  const RENDERERS = { results: resultsView, tickets: ticketsView, attacks: attacksView, memory: memoryView };

  function render() {
    hideTooltip();
    for (const tab of tabs) {
      const selected = tab.dataset.view === state.view;
      tab.setAttribute("aria-selected", String(selected));
      tab.tabIndex = selected ? 0 : -1;
    }
    for (const view of VIEWS) {
      document.getElementById(`view-${view}`).hidden = view !== state.view;
    }
    const { filters, content } = RENDERERS[state.view]();
    document.getElementById("filters").replaceChildren(...filters.flat().filter(Boolean));
    document.getElementById(`view-${state.view}`).replaceChildren(...content.flat(Infinity).filter(Boolean));
  }

  function applyTheme(theme) {
    if (theme === "auto") {
      delete document.documentElement.dataset.theme;
    } else {
      document.documentElement.dataset.theme = theme;
    }
    const label = theme[0].toUpperCase() + theme.slice(1);
    themeToggle.textContent = label;
    themeToggle.setAttribute("aria-label", `Colour theme: ${label}`);
    themeToggle.dataset.theme = theme;
  }

  function storedTheme() {
    try {
      const value = window.localStorage.getItem(THEME_KEY);
      return THEMES.includes(value) ? value : "auto";
    } catch {
      return "auto";
    }
  }

  themeToggle.addEventListener("click", () => {
    const next = THEMES[(THEMES.indexOf(themeToggle.dataset.theme) + 1) % THEMES.length];
    applyTheme(next);
    try {
      window.localStorage.setItem(THEME_KEY, next);
    } catch {
      return;
    }
  });

  for (const tab of tabs) {
    tab.addEventListener("click", () => update({ view: tab.dataset.view }));
    tab.addEventListener("keydown", (event) => {
      const offset = { ArrowRight: 1, ArrowLeft: -1 }[event.key];
      if (!offset) return;
      event.preventDefault();
      const next = tabs[(tabs.indexOf(tab) + offset + tabs.length) % tabs.length];
      next.focus();
      update({ view: next.dataset.view });
    });
  }

  window.addEventListener("hashchange", () => {
    readHash();
    render();
  });
  window.addEventListener("scroll", hideTooltip, { passive: true });

  document.getElementById("run-meta").textContent = `${DATA.split} split · ${seedLabel(seeds)} · ${DATA.model} · ${
    DATA.backend === "meko" ? "Meko memory" : "local memory stand-in"
  }`;
  applyTheme(storedTheme());
  readHash();
  writeHash();
  render();
})();
