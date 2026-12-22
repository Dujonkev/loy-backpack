/* Sac à dos LED : carte Lovelace (licence MIT). */
(() => {
/* Socle commun des cartes Django (Dujonkev) : rendu, entités, thème et langue. */
const esc = (v) =>
  String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const icon = (name) => `<ha-icon icon="mdi:${name}"></ha-icon>`;
const BAD = new Set(["unknown", "unavailable", "", undefined, null]);

class DjCard extends HTMLElement {
  /* À définir : static platform, anchor (translation_key repère), hero, texts ; body(). */
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = {};
    this._ids = {};
    this._sig = "";
    this.shadowRoot.addEventListener("click", (ev) => this._click(ev));
  }

  static getStubConfig() { return {}; }

  static getConfigForm() {
    return {
      schema: [
        { name: "title", selector: { text: {} } },
        { name: "device", selector: { device: { integration: this.platform } } },
      ],
    };
  }

  setConfig(config) {
    this._config = { ...(config || {}) };
    this._sig = "";
    if (this._hass) this._refresh();
  }

  getCardSize() { return 6; }
  getGridOptions() { return { columns: 12, min_columns: 6, rows: "auto" }; }

  set hass(hass) {
    const first = !this._hass || this._hass.entities !== hass.entities;
    this._hass = hass;
    if (first) this._map();
    this._refresh();
  }

  connectedCallback() {
    this._timer = setInterval(() => this._refresh(true), 30000);
  }
  disconnectedCallback() { clearInterval(this._timer); }

  get fr() { return (this._hass?.language || "fr").toLowerCase().startsWith("fr"); }
  t(key) { const x = this.constructor.texts[key]; return x ? x[this.fr ? 0 : 1] : key; }

  /* Entités retrouvées par leur rôle (translation_key) : renommer une entité ne casse rien. */
  _map() {
    const { platform, anchor, wide } = this.constructor;
    const all = Object.values(this._hass.entities || {}).filter((e) => e.platform === platform);
    const device = this._config.device || all.find((e) => e.translation_key === anchor)?.device_id;
    this._device = device;
    this._ids = {};
    this._all = wide ? all : all.filter((e) => e.device_id === device);
    for (const e of this._all) {
      const key = `${e.entity_id.split(".")[0]}.${e.translation_key}`;
      if (!(key in this._ids)) this._ids[key] = e.entity_id;
    }
  }

  id(key) { return this._ids[key]; }
  st(key) { return this._hass.states[this._ids[key]]; }
  ok(key) { const s = this.st(key); return s && !BAD.has(s.state) ? s : null; }
  val(key) { return this.ok(key)?.state ?? null; }
  num(key) { const v = parseFloat(this.val(key)); return Number.isFinite(v) ? v : null; }
  on(key) { return this.val(key) === "on"; }
  attr(key, name) { return this.st(key)?.attributes?.[name]; }
  /* État affiché comme dans Home Assistant : traduit, avec unité. */
  show(key) {
    const s = this.ok(key);
    if (!s) return "—";
    return this._hass.formatEntityState ? this._hass.formatEntityState(s) : `${s.state} ${s.attributes.unit_of_measurement || ""}`.trim();
  }
  fmt(n, digits = 0) {
    return n == null ? "—" : Number(n).toLocaleString(this.fr ? "fr-FR" : "en-GB", { maximumFractionDigits: digits });
  }
  minutes(m) {
    if (m == null) return "—";
    m = Math.round(m);
    return m < 60 ? `${m} min` : `${Math.floor(m / 60)} h ${String(m % 60).padStart(2, "0")}`;
  }
  ago(iso) {
    const ms = Date.now() - Date.parse(iso);
    if (!Number.isFinite(ms)) return "—";
    const m = Math.max(0, Math.round(ms / 60000));
    const txt = m < 1 ? null : m < 60 ? `${m} min` : m < 1440 ? `${Math.floor(m / 60)} h` : `${Math.floor(m / 1440)} ${this.fr ? "j" : "d"}`;
    if (!txt) return this.fr ? "à l'instant" : "just now";
    return this.fr ? `il y a ${txt}` : `${txt} ago`;
  }
  time(iso) { return new Date(iso).toLocaleTimeString(this.fr ? "fr-FR" : "en-GB", { hour: "2-digit", minute: "2-digit" }); }
  day(iso) {
    const d = new Date(iso), days = Math.round((new Date().setHours(0, 0, 0, 0) - new Date(iso).setHours(0, 0, 0, 0)) / 864e5);
    if (days === 0) return this.fr ? "Aujourd'hui" : "Today";
    if (days === 1) return this.fr ? "Hier" : "Yesterday";
    return d.toLocaleDateString(this.fr ? "fr-FR" : "en-GB", { weekday: "short", day: "numeric", month: "short" });
  }

  call(domain, service, data, target) {
    return this._hass.callService(domain, service, data || {}, target).catch((err) => this.toast(err?.message || String(err)));
  }
  toast(message) {
    this.dispatchEvent(new CustomEvent("hass-notification", { bubbles: true, composed: true, detail: { message } }));
  }
  more(entityId) {
    if (entityId) this.dispatchEvent(new CustomEvent("hass-more-info", { bubbles: true, composed: true, detail: { entityId } }));
  }

  _click(ev) {
    const el = ev.composedPath().find((n) => n.dataset && (n.dataset.act || n.dataset.more));
    if (!el || el.disabled) return;
    if (el.dataset.more) return this.more(el.dataset.more);
    this.act(el.dataset.act, el.dataset.arg, el);
  }
  act() {}

  /* Confirmation en deux appuis pour les gestes sensibles. */
  confirm(key) {
    if (this._confirm === key) { this._confirm = null; clearTimeout(this._confirmTimer); return true; }
    this._confirm = key;
    clearTimeout(this._confirmTimer);
    this._confirmTimer = setTimeout(() => { this._confirm = null; this._refresh(true); }, 4000);
    this._refresh(true);
    return false;
  }

  _refresh(force) {
    if (!this._hass) return;
    const sig = this._all?.map((e) => { const s = this._hass.states[e.entity_id]; return s ? s.state + s.last_updated : ""; }).join("|") + this._hass.language;
    if (!force && sig === this._sig) return;
    this._sig = sig;
    // Une saisie en cours survit au nouveau rendu.
    const active = this.shadowRoot.activeElement;
    const inputs = [...this.shadowRoot.querySelectorAll("input[id]")].map((i) => [i.id, i.value, i === active, i.selectionStart]);
    const missing = !this._all?.length;
    const [a, b] = this.constructor.hero;
    this.shadowRoot.innerHTML = `<style>${BASE_CSS}${this.constructor.css || ""}</style>
      <ha-card style="--a:${a};--b:${b}">${missing ? `<div class="empty">${esc(this.t("missing"))}</div>` : this.body()}</ha-card>`;
    for (const [id, value, focus, pos] of inputs) {
      const el = this.shadowRoot.getElementById(id);
      if (!el) continue;
      el.value = value;
      if (focus) { el.focus(); try { el.setSelectionRange(pos, pos); } catch { /* champ sans sélection */ } }
    }
    this.after?.();
  }

  /* Morceaux réutilisés. */
  tile(ic, value, label, key, tone = "") {
    const id = key && this.id(key);
    return `<${id ? `button data-more="${esc(id)}"` : "div"} class="tile ${tone}">${icon(ic)}<b>${esc(value)}</b><small>${esc(label)}</small></${id ? "button" : "div"}>`;
  }
  btn(act, ic, label, cls = "", arg = "") {
    return `<button class="btn ${cls}" data-act="${act}" data-arg="${esc(arg)}">${ic ? icon(ic) : ""}<span>${esc(label)}</span></button>`;
  }
  bar(pct, tone = "") {
    return `<div class="bar ${tone}"><i style="width:${Math.max(0, Math.min(100, pct || 0))}%"></i></div>`;
  }
}

const BASE_CSS = `
:host{display:block}*{box-sizing:border-box}
ha-card{--ic:color-mix(in srgb,var(--a) 72%,var(--primary-text-color));overflow:hidden;padding:0;color:var(--primary-text-color)}
button{font:inherit;color:inherit;border:0;background:none;padding:0;margin:0;cursor:pointer;text-align:inherit}
button:focus-visible,input:focus-visible{outline:2px solid var(--primary-color);outline-offset:2px}
button:disabled{opacity:.45;cursor:default}
ha-icon{--mdc-icon-size:20px;display:inline-flex;flex:none}
.hero{padding:18px;color:#fff;background:linear-gradient(135deg,var(--a),var(--b));display:flex;flex-direction:column;gap:14px}
.top{display:flex;align-items:center;gap:12px}.grow{flex:1;min-width:0}
.name{font-size:20px;font-weight:700;line-height:1.2;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.sub{font-size:13.5px;opacity:.9;margin-top:2px}
.big{font-size:44px;font-weight:750;line-height:1;font-variant-numeric:tabular-nums;letter-spacing:-.02em}
.pill{display:inline-flex;align-items:center;gap:6px;padding:6px 11px;border-radius:99px;background:rgba(255,255,255,.2);font-size:13px;font-weight:600;white-space:nowrap}
.pill ha-icon{--mdc-icon-size:16px}
.row{display:flex;gap:10px;align-items:center}
.in{padding:16px;display:flex;flex-direction:column;gap:12px}
.h{display:flex;justify-content:space-between;align-items:center;font-size:15px;font-weight:700;margin-top:4px}
.h small{font-weight:500;font-size:13px;color:var(--secondary-text-color)}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(96px,1fr));gap:8px}
.tile{display:flex;flex-direction:column;gap:3px;padding:12px;border-radius:16px;background:var(--secondary-background-color,rgba(127,127,127,.1));min-width:0}
.tile ha-icon{color:var(--ic);margin-bottom:4px}.tile b{font-size:17px;font-weight:700;overflow-wrap:anywhere;font-variant-numeric:tabular-nums}
.tile small{font-size:12.5px;color:var(--secondary-text-color);line-height:1.25}
.tile.warn ha-icon{color:var(--warning-color,#c77700)}.tile.bad ha-icon{color:var(--error-color,#d33)}.tile.good ha-icon{color:var(--success-color,#2e9d57)}
.btns{display:flex;gap:8px;flex-wrap:wrap}
.btn{flex:1 1 0;min-width:88px;min-height:46px;display:flex;align-items:center;justify-content:center;gap:8px;padding:8px 12px;border-radius:14px;font-size:14.5px;font-weight:650;background:var(--secondary-background-color,rgba(127,127,127,.12));transition:transform .1s}
.btn:active{transform:scale(.97)}
.btn.main{background:var(--a);color:#fff}.btn.hot{background:var(--error-color,#d33);color:#fff}
.hero .btn{background:rgba(255,255,255,.2);color:#fff}.hero .btn.main{background:#fff;color:var(--b)}.hero .btn.on{background:#fff;color:var(--b)}
.bar{height:9px;border-radius:9px;background:var(--divider-color,rgba(127,127,127,.25));overflow:hidden}
.bar i{display:block;height:100%;border-radius:9px;background:var(--a);transition:width .4s}.bar.good i{background:var(--success-color,#2e9d57)}.bar.warn i{background:var(--warning-color,#c77700)}
.hero .bar{background:rgba(255,255,255,.28)}.hero .bar i{background:#fff}
.list{display:flex;flex-direction:column}
.item{display:flex;align-items:center;gap:12px;padding:10px 0;width:100%}.item+.item{border-top:1px solid var(--divider-color,rgba(127,127,127,.2))}
.item .ic{width:36px;height:36px;border-radius:12px;display:grid;place-items:center;background:var(--secondary-background-color,rgba(127,127,127,.12));color:var(--ic)}
.item b{display:block;font-size:14.5px;font-weight:650;overflow:hidden;text-overflow:ellipsis}.item small{display:block;font-size:13px;color:var(--secondary-text-color)}
.item .end{margin-left:auto;font-size:13.5px;font-weight:600;white-space:nowrap;font-variant-numeric:tabular-nums}
.note{display:flex;gap:10px;align-items:center;padding:11px 13px;border-radius:14px;font-size:14px;background:color-mix(in srgb,var(--warning-color,#c77700) 18%,transparent)}
.note.bad{background:color-mix(in srgb,var(--error-color,#d33) 16%,transparent)}
.empty{padding:28px 18px;text-align:center;color:var(--secondary-text-color);font-size:14.5px}
input[type=text]{flex:1;min-width:0;height:46px;padding:0 14px;border-radius:14px;border:1px solid var(--divider-color,rgba(127,127,127,.35));background:var(--card-background-color,#fff);color:var(--primary-text-color);font:inherit;font-size:16px}
@media (prefers-reduced-motion:reduce){*{transition:none!important;animation:none!important}}
`;

const register = (type, cls, name, description, repo) => {
  if (!customElements.get(type)) customElements.define(type, cls);
  window.customCards = window.customCards || [];
  if (!window.customCards.some((c) => c.type === type)) {
    window.customCards.push({ type, name, description, preview: true, documentationURL: `https://github.com/Dujonkev/${repo}` });
  }
};

const COLORS = [["Blanc", "White", [255, 255, 255]], ["Rouge", "Red", [255, 50, 50]], ["Orange", "Orange", [255, 140, 0]], ["Jaune", "Yellow", [255, 215, 0]], ["Vert", "Green", [0, 220, 90]], ["Cyan", "Cyan", [0, 200, 255]], ["Bleu", "Blue", [60, 110, 255]], ["Rose", "Pink", [255, 70, 150]]];
const ICONS = [["heart", "heart", "Cœur", "Heart"], ["warning", "alert", "Alerte", "Warning"], ["battery", "battery", "Batterie", "Battery"], ["bike", "bike", "Vélo", "Bike"], ["stop", "octagon", "Stop", "Stop"], ["coffee", "coffee", "Café", "Coffee"], ["check", "check-circle", "OK", "OK"], ["smile", "emoticon-happy", "Sourire", "Smile"], ["tree", "pine-tree", "Sapin", "Tree"], ["gift", "gift", "Cadeau", "Gift"], ["snowflake", "snowflake", "Flocon", "Snow"], ["star", "star", "Étoile", "Star"]];

class LoyBackpackCard extends DjCard {
  static platform = "loy_backpack";
  static anchor = "ecran";
  static hero = ["#5f3dc4", "#0b7285"];
  static texts = {
    missing: ["Aucun sac LED trouvé.", "No LED backpack found."], near: ["À portée", "In range"], far: ["Hors de portée", "Out of range"], idle: ["Animation d'origine", "Original animation"], ph: ["Écris un message…", "Write a message…"], send: ["Envoyer", "Send"],
    left: ["Gauche", "Left"], hazard: ["Détresse", "Hazard"], right: ["Droite", "Right"], icons: ["Icônes", "Icons"], count: ["Avant Noël", "To Christmas"], clear: ["Animation d'origine", "Original animation"], signals: ["Clignotants", "Turn signals"], xmas: ["Noël", "Christmas"],
  };
  static css = `.screen{width:min(200px,60%);aspect-ratio:1;margin:0 auto;padding:10px;border-radius:20px;background:#0b0d10;box-shadow:0 8px 24px rgba(0,0,0,.35)}.screen img,.screen div{width:100%;height:100%;border-radius:10px;background:#000;image-rendering:pixelated;display:grid;place-items:center;color:#5c6470}
  .cap{text-align:center;font-size:14px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.colors{display:flex;justify-content:space-between;gap:6px}.c{width:34px;height:34px;border-radius:50%;border:2px solid var(--divider-color)}.c.on{box-shadow:0 0 0 2px var(--card-background-color,#fff),0 0 0 4px var(--a)}
  .grid{display:grid;grid-template-columns:repeat(4,1fr);gap:8px}.g{display:flex;flex-direction:column;align-items:center;gap:4px;padding:10px 2px;border-radius:14px;font-size:12.5px;background:var(--secondary-background-color,rgba(127,127,127,.12))}.g ha-icon{--mdc-icon-size:24px;color:var(--ic)}.sig{background:color-mix(in srgb,#ff8c00 22%,transparent)}`;

  setConfig(config) { this._color = this._color || 0; super.setConfig(config); }
  get target() { return this._config.entity || this.id("notify.ecran"); }

  body() {
    const near = this._config.presence_entity ? this._hass.states[this._config.presence_entity]?.state === "on" : this._all.some((e) => e.entity_id.startsWith("binary_sensor.") && this._hass.states[e.entity_id]?.state === "on");
    const image = this._hass.states[this._config.image_entity] || this._all.map((e) => e.entity_id.startsWith("image.") && this._hass.states[e.entity_id]).find(Boolean);
    const pic = image?.attributes?.entity_picture, msg = this._hass.states[this.target]?.attributes?.message_affiche;
    return `<div class="hero"><div class="top"><div class="grow name">${esc(this._config.title || this._hass.devices?.[this._device]?.name_by_user || this._hass.devices?.[this._device]?.name || "LOY")}</div><span class="pill">${icon(near ? "bluetooth-connect" : "bluetooth-off")}${esc(this.t(near ? "near" : "far"))}</span></div>
        <div class="screen">${pic ? `<img src="${esc(pic)}" alt="">` : `<div>${icon("bag-personal")}</div>`}</div><div class="cap">${esc(msg || this.t("idle"))}</div></div>
      <div class="in">
        <div class="row"><input type="text" id="msg" maxlength="255" placeholder="${esc(this.t("ph"))}" aria-label="${esc(this.t("ph"))}"><button class="btn main" style="flex:none" data-act="send">${icon("send")}<span>${esc(this.t("send"))}</span></button></div>
        <div class="colors">${COLORS.map(([fr, en, rgb], i) => `<button class="c ${i === this._color ? "on" : ""}" data-act="color" data-arg="${i}" aria-label="${this.fr ? fr : en}" style="background:rgb(${rgb})"></button>`).join("")}</div>
        <div class="h"><span>${esc(this.t("signals"))}</span></div>
        <div class="btns">${this.btn("sig", "arrow-left-bold", this.t("left"), "sig", "gauche")}${this.btn("sig", "hazard-lights", this.t("hazard"), "sig", "detresse")}${this.btn("sig", "arrow-right-bold", this.t("right"), "sig", "droite")}</div>
        <div class="h"><span>${esc(this.t("icons"))}</span></div>
        <div class="grid">${ICONS.map(([id, ic, fr, en]) => `<button class="g" data-act="icon" data-arg="${id}">${icon(ic)}<span>${this.fr ? fr : en}</span></button>`).join("")}</div>
        <div class="btns">${this.btn("xmas", "calendar-clock", this.t("count"))}${this.btn("clear", "restore", this.t("clear"))}</div>
      </div>`;
  }
  after() {
    const input = this.shadowRoot.getElementById("msg");
    if (input) input.onkeydown = (ev) => { if (ev.key === "Enter") this.act("send"); };
  }
  _svc(service, data = {}) {
    if (this._config.duration !== undefined && service !== "effacer") data.duree = this._config.duration;
    this.call("loy_backpack", service, data, { entity_id: this.target });
  }
  act(what, arg) {
    const couleur = COLORS[this._color][2];
    if (what === "color") { this._color = Number(arg); this._refresh(true); }
    if (what === "send") {
      const input = this.shadowRoot.getElementById("msg"), texte = input.value.trim();
      if (!texte) return input.focus();
      input.value = "";
      this._svc("afficher_texte", { texte, couleur });
    }
    if (what === "sig") this._svc("clignotant", { direction: arg });
    if (what === "icon") this._svc("afficher_icone", { icone: arg });
    if (what === "clear") this._svc("effacer");
    if (what === "xmas") {
      const now = new Date(), past = now.getMonth() === 11 && now.getDate() > 25;
      this._svc("compte_a_rebours", { date: `${now.getFullYear() + (past ? 1 : 0)}-12-25`, evenement: this.t("xmas"), couleur });
    }
  }
}
register("loy-backpack-card", LoyBackpackCard, "Sac à dos LED LOY", "Aperçu 64×64, messages, clignotants et icônes.", "loy-backpack");
})();
