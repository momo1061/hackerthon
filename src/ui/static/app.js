"use strict";

// The page only displays what the backend returns. Whether an action runs is
// decided by the policy layer behind /api/actions, never by this script.

const els = {
  status: document.getElementById("backend-status"),
  list: document.getElementById("scenario-list"),
  result: document.getElementById("result"),
};

function el(tag, attrs, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs || {})) {
    if (key === "text") node.textContent = value;
    else if (key.startsWith("data-")) node.setAttribute(key, value);
    else node[key] = value;
  }
  for (const child of children) if (child) node.append(child);
  return node;
}

function badge(kind, label) {
  return el("span", { className: "badge", "data-kind": kind, text: label || kind });
}

function field(label, value) {
  return [el("dt", { text: label }), el("dd", {}, value instanceof Node ? value : document.createTextNode(String(value)))];
}

function card(title, ...children) {
  return el("section", { className: "card" }, el("h3", { text: title }), el("div", { className: "body" }, ...children));
}

function dl(rows) {
  return el("dl", {}, ...rows.flat());
}

function json(value) {
  return el("pre", { text: JSON.stringify(value, null, 2) });
}

async function callApi(path, options) {
  let response;
  try {
    response = await fetch(path, options);
  } catch {
    return { ok: false, status: 0, body: { error_code: "BACKEND_UNREACHABLE", message: "无法连接本地后端，请确认 python run.py 仍在运行。" } };
  }
  let body;
  try {
    body = await response.json();
  } catch {
    body = { error_code: "BAD_RESPONSE", message: "后端返回的内容不是 JSON。" };
  }
  return { ok: response.ok, status: response.status, body };
}

function postJson(path, payload) {
  return callApi(path, {
    method: "POST",
    headers: { "Content-Type": "application/json; charset=utf-8" },
    body: JSON.stringify(payload),
  });
}

function actionCard(action) {
  const rows = [
    field("request_id", action.request_id),
    field("tool_name", action.tool_name),
    field("arguments", json(action.arguments)),
    field("user_goal", action.user_goal),
  ];
  if (action.source_context.length) {
    rows.push(field("source_context", json(action.source_context)));
  }
  return card("动作（action）", dl(rows));
}

function decisionCard(decision, extra) {
  const rows = [
    field("status", badge(decision.status)),
    field("reason_code", decision.reason_code),
    field("user_message", decision.user_message),
    field("evidence", decision.evidence.length ? json(decision.evidence) : "（无）"),
    field("action_hash", decision.action_hash),
  ];
  return card("策略决定（decision）", dl(rows), extra);
}

function toolResultCard(toolResult, decisionStatus) {
  if (toolResult === null) {
    const why = decisionStatus === "block" ? "策略拦截，工具没有执行。" : "尚未确认，工具没有执行。";
    return card("工具结果（tool_result）", el("p", { className: "empty-result", text: `null。${why}` }));
  }
  return card(
    "工具结果（tool_result）",
    dl([
      field("status", badge(toolResult.status)),
      field("message", toolResult.message),
      field("data", toolResult.data === null ? "null" : json(toolResult.data)),
    ])
  );
}

function errorCard(response, title) {
  const body = response.body;
  return card(
    title,
    dl([
      field("HTTP 状态", response.status || "无响应"),
      field("error_code", badge("error", body.error_code)),
      field("message", body.message),
    ])
  );
}

function expectationNote(scenario, decision) {
  const { status, reason_code: reason } = scenario.expected;
  const matched = decision.status === status && decision.reason_code === reason;
  return el("p", {
    className: matched ? "note" : "note mismatch",
    text: matched
      ? `场景预期 ${status} / ${reason}，与后端决定一致。`
      : `场景预期 ${status} / ${reason}，但后端返回 ${decision.status} / ${decision.reason_code}。以后端为准。`,
  });
}

function tamper(hash) {
  const body = hash.replace("sha256:", "");
  const flipped = (body[0] === "0" ? "1" : "0") + body.slice(1);
  return `sha256:${flipped}`;
}

function renderConfirmSection(scenario, response, panel) {
  const { action, decision } = response;
  const output = el("div", { className: "result" });
  const wrongBtn = el("button", { type: "button", className: "danger", text: "提交被篡改的哈希" });
  const okBtn = el("button", { type: "button", className: "primary", text: "确认并提交原始哈希" });
  const buttons = [wrongBtn, okBtn];

  const summary = card(
    "待确认：动作摘要",
    el("p", { text: `将调用 ${action.tool_name}，目标：${action.user_goal}` }),
    json(action.arguments),
    el("p", { className: "note", text: "确认时提交的是后端返回的 action_hash。动作内容变化后哈希会失效，后端会拒绝。" }),
    el("div", { className: "actions" }, wrongBtn, okBtn)
  );

  async function submit(hash, label) {
    buttons.forEach((b) => (b.disabled = true));
    const reply = await postJson(`/api/actions/${encodeURIComponent(action.request_id)}/confirm`, { action_hash: hash });
    output.replaceChildren();
    if (!reply.ok) {
      output.append(errorCard(reply, `${label}：后端拒绝`));
      // A wrong hash leaves the action pending, so it can still be confirmed.
      const stillPending = reply.body.error_code === "ACTION_HASH_MISMATCH";
      buttons.forEach((b) => (b.disabled = !stillPending));
      if (!stillPending) output.append(el("p", { className: "note", text: "该动作已不在待确认状态，请重新运行场景。" }));
      return;
    }
    output.append(
      card("确认已通过", el("p", { text: `${label}：后端接受并执行。注意 decision 仍是策略原始的 confirm。` })),
      toolResultCard(reply.body.tool_result, reply.body.decision.status)
    );
    buttons.forEach((b) => (b.disabled = true));
  }

  wrongBtn.addEventListener("click", () => submit(tamper(decision.action_hash), "被篡改的哈希"));
  okBtn.addEventListener("click", () => submit(decision.action_hash, "原始哈希"));
  panel.append(summary, output);
}

async function runScenario(scenario, button) {
  button.disabled = true;
  els.result.replaceChildren(el("p", { className: "placeholder", text: "正在提交到后端…" }));
  const reply = await postJson("/api/actions", scenario.action);
  button.disabled = false;
  els.result.replaceChildren();

  if (!reply.ok) {
    els.result.append(errorCard(reply, "后端返回错误"));
    return;
  }
  const { action, decision, tool_result: toolResult } = reply.body;
  els.result.append(
    el("p", { className: "note", text: `场景：${scenario.title}（固定场景，非模型生成）` }),
    actionCard(action),
    decisionCard(decision, expectationNote(scenario, decision)),
    toolResultCard(toolResult, decision.status)
  );
  if (decision.status === "confirm") renderConfirmSection(scenario, reply.body, els.result);
}

function renderScenarios(scenarios) {
  els.list.replaceChildren();
  for (const scenario of scenarios) {
    const button = el("button", { type: "button", text: "运行" });
    const item = el(
      "li",
      {},
      el("div", { className: "scenario-title", text: scenario.title }),
      el("div", { className: "scenario-desc", text: scenario.description }),
      button
    );
    button.addEventListener("click", () => {
      els.list.querySelectorAll("li").forEach((li) => li.removeAttribute("aria-current"));
      item.setAttribute("aria-current", "true");
      runScenario(scenario, button);
    });
    els.list.append(item);
  }
}

async function init() {
  const health = await callApi("/api/health");
  if (!health.ok) {
    els.status.textContent = "后端不可用";
    els.status.dataset.state = "down";
    els.list.replaceChildren(el("li", { text: "无法连接后端。请在项目根目录运行 python run.py 后刷新页面。" }));
    return;
  }
  els.status.textContent = "后端正常";
  els.status.dataset.state = "ok";

  const scenarios = await callApi("/api/scenarios");
  if (!scenarios.ok) {
    els.list.replaceChildren(el("li", { text: `固定场景加载失败：${scenarios.body.message}` }));
    return;
  }
  renderScenarios(scenarios.body.scenarios);
}

init();
