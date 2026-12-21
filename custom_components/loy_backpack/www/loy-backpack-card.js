/* LOY Backpack LED Matrix Lovelace Card */

const LOY_COLORS = [
  { name: "White", rgb: [255, 255, 255], hex: "#ffffff" },
  { name: "Red", rgb: [255, 50, 50], hex: "#ff3232" },
  { name: "Orange", rgb: [255, 140, 0], hex: "#ff8c00" },
  { name: "Yellow", rgb: [255, 215, 0], hex: "#ffd700" },
  { name: "Green", rgb: [0, 220, 90], hex: "#00dc5a" },
  { name: "Cyan", rgb: [0, 200, 255], hex: "#00c8ff" },
  { name: "Blue", rgb: [60, 110, 255], hex: "#3c6eff" },
  { name: "Pink", rgb: [255, 70, 150], hex: "#ff4696" },
];

const LOY_ICONS = [
  { id: "heart", label: "Heart", symbol: "\u2665" },
  { id: "warning", label: "Warning", symbol: "!" },
  { id: "battery", label: "Battery", symbol: "\u26A1" },
  { id: "bike", label: "Bike", symbol: "\u27A4" },
  { id: "stop", label: "Stop", symbol: "\u25A0" },
  { id: "coffee", label: "Coffee", symbol: "\u2615" },
  { id: "check", label: "Check", symbol: "\u2713" },
  { id: "smile", label: "Smile", symbol: "\u263A" },
];

class LoyBackpackCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = null;
    this._hass = null;
    this._selectedColor = LOY_COLORS[0].rgb;
    this._rendered = false;
  }

  static getStubConfig() {
    return {
      entity: "notify.loy_backpack_screen",
      title: "LOY Backpack",
    };
  }

  setConfig(config) {
    if (!config || !config.entity) {
      throw new Error("Please specify a LOY Backpack notify entity ('entity').");
    }
    this._config = {
      title: "LOY Backpack",
      duration: undefined,
      ...config,
    };
    this._render();
    this._updateState();
  }

  set hass(hass) {
    this._hass = hass;
    if (!this._rendered && this._config) {
      this._render();
    }
    this._updateState();
  }

  getCardSize() {
    return 5;
  }

  _resolveSiblingEntity(domain, suffixes) {
    if (!this._hass || !this._config?.entity) {
      return null;
    }
    const notifyId = this._config.entity;
    const objId = notifyId.includes(".") ? notifyId.split(".")[1] : notifyId;
    const prefix = objId.replace(/_(ecran|screen)$/, "");
    for (const suffix of suffixes) {
      const candidate = `${domain}.${prefix}_${suffix}`;
      if (this._hass.states[candidate]) {
        return candidate;
      }
    }
    return null;
  }

  _getImageEntityId() {
    return (
      this._config?.image_entity ||
      this._resolveSiblingEntity("image", ["apercu", "screen_preview", "apercu_de_l_ecran"])
    );
  }

  _getPresenceEntityId() {
    return (
      this._config?.presence_entity ||
      this._resolveSiblingEntity("binary_sensor", ["a_portee", "in_range"])
    );
  }

  _callService(service, data = {}) {
    if (!this._hass || !this._config?.entity) {
      return;
    }
    const payload = { ...data };
    if (
      this._config.duration !== undefined &&
      payload.duree === undefined &&
      service !== "effacer"
    ) {
      payload.duree = this._config.duration;
    }
    this._hass.callService("loy_backpack", service, payload, {
      entity_id: this._config.entity,
    });
  }

  _sendMessage() {
    const input = this.shadowRoot?.getElementById("msg-input");
    if (!input) {
      return;
    }
    const text = input.value.trim();
    if (!text) {
      this._callService("effacer");
      return;
    }
    this._callService("afficher_texte", {
      texte: text,
      couleur: this._selectedColor,
    });
    input.value = "";
  }

  _render() {
    if (!this.shadowRoot || !this._config) {
      return;
    }
    this._rendered = true;
    this.shadowRoot.innerHTML = "";

    const style = document.createElement("style");
    style.textContent = `
      ha-card {
        padding: 16px;
        display: flex;
        flex-direction: column;
        gap: 14px;
      }
      .header {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 8px;
      }
      .title {
        font-size: 1.1rem;
        font-weight: 600;
        color: var(--primary-text-color);
      }
      .badge {
        font-size: 0.75rem;
        font-weight: 600;
        padding: 3px 9px;
        border-radius: 999px;
        background: var(--divider-color, rgba(127,127,127,0.2));
        color: var(--secondary-text-color);
      }
      .badge.online {
        background: rgba(0, 200, 90, 0.18);
        color: var(--success-color, #2e7d32);
      }
      .preview-wrap {
        display: flex;
        flex-direction: column;
        align-items: center;
        gap: 6px;
      }
      .bezel {
        width: 176px;
        height: 176px;
        padding: 10px;
        border-radius: 16px;
        background: #0d0f12;
        box-shadow: inset 0 0 0 2px rgba(255,255,255,0.08), 0 4px 12px rgba(0,0,0,0.3);
        display: flex;
        align-items: center;
        justify-content: center;
      }
      .screen {
        width: 100%;
        height: 100%;
        image-rendering: pixelated;
        image-rendering: crisp-edges;
        border-radius: 8px;
        background: #000;
        object-fit: contain;
      }
      .caption {
        font-size: 0.8rem;
        color: var(--secondary-text-color);
        max-width: 100%;
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
        min-height: 1.1em;
      }
      .input-row {
        display: flex;
        gap: 8px;
      }
      input[type="text"] {
        flex: 1;
        min-width: 0;
        padding: 8px 12px;
        border-radius: 10px;
        border: 1px solid var(--divider-color, rgba(127,127,127,0.35));
        background: var(--card-background-color, transparent);
        color: var(--primary-text-color);
        font-size: 0.92rem;
        outline: none;
      }
      input[type="text"]:focus {
        border-color: var(--primary-color);
      }
      button {
        border: 1px solid var(--divider-color, rgba(127,127,127,0.28));
        background: var(--secondary-background-color, rgba(127,127,127,0.12));
        color: var(--primary-text-color);
        border-radius: 10px;
        padding: 8px 12px;
        font-size: 0.85rem;
        font-weight: 500;
        cursor: pointer;
        transition: transform 0.08s ease, background 0.15s ease;
      }
      button:active {
        transform: scale(0.96);
      }
      button.primary {
        background: var(--primary-color);
        color: var(--text-primary-color, #fff);
        border-color: transparent;
      }
      button.signal {
        background: rgba(255, 140, 0, 0.14);
        border-color: rgba(255, 140, 0, 0.45);
        font-weight: 600;
      }
      .colors {
        display: flex;
        align-items: center;
        justify-content: center;
        gap: 8px;
        flex-wrap: wrap;
      }
      .chip {
        width: 24px;
        height: 24px;
        border-radius: 50%;
        padding: 0;
        border: 2px solid rgba(127,127,127,0.4);
      }
      .chip.active {
        box-shadow: 0 0 0 2px var(--card-background-color, #fff), 0 0 0 4px var(--primary-color);
      }
      .row-3 {
        display: grid;
        grid-template-columns: repeat(3, 1fr);
        gap: 8px;
      }
      .icons {
        display: grid;
        grid-template-columns: repeat(4, 1fr);
        gap: 6px;
      }
      .icon-btn {
        display: flex;
        flex-direction: column;
        align-items: center;
        gap: 2px;
        padding: 6px 4px;
        font-size: 0.72rem;
      }
      .icon-btn span.sym {
        font-size: 1rem;
        line-height: 1.1;
      }
      .footer {
        display: flex;
        justify-content: stretch;
      }
      .footer button {
        width: 100%;
      }
    `;

    const card = document.createElement("ha-card");

    // Header
    const header = document.createElement("div");
    header.className = "header";
    const titleEl = document.createElement("div");
    titleEl.className = "title";
    titleEl.textContent = this._config.title || "LOY Backpack";
    const badgeEl = document.createElement("div");
    badgeEl.id = "status-badge";
    badgeEl.className = "badge";
    badgeEl.textContent = "—";
    header.append(titleEl, badgeEl);

    // 64x64 Live Preview
    const previewWrap = document.createElement("div");
    previewWrap.className = "preview-wrap";
    const bezel = document.createElement("div");
    bezel.className = "bezel";
    const img = document.createElement("img");
    img.id = "screen-img";
    img.className = "screen";
    img.alt = "LOY Backpack 64x64 preview";
    bezel.appendChild(img);
    const caption = document.createElement("div");
    caption.id = "screen-caption";
    caption.className = "caption";
    previewWrap.append(bezel, caption);

    // Quick Message Input
    const inputRow = document.createElement("div");
    inputRow.className = "input-row";
    const input = document.createElement("input");
    input.id = "msg-input";
    input.type = "text";
    input.maxLength = 255;
    input.placeholder = "Message…";
    input.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter") {
        this._sendMessage();
      }
    });
    const sendBtn = document.createElement("button");
    sendBtn.type = "button";
    sendBtn.className = "primary";
    sendBtn.textContent = "Send";
    sendBtn.addEventListener("click", () => this._sendMessage());
    inputRow.append(input, sendBtn);

    // Color chips
    const colorsRow = document.createElement("div");
    colorsRow.className = "colors";
    LOY_COLORS.forEach((entry, idx) => {
      const chip = document.createElement("button");
      chip.type = "button";
      chip.className = idx === 0 ? "chip active" : "chip";
      chip.title = entry.name;
      chip.setAttribute("aria-label", entry.name);
      chip.style.background = entry.hex;
      chip.addEventListener("click", () => {
        this._selectedColor = entry.rgb;
        colorsRow.querySelectorAll(".chip").forEach((el) => el.classList.remove("active"));
        chip.classList.add("active");
      });
      colorsRow.appendChild(chip);
    });

    // Turn signals
    const signalsRow = document.createElement("div");
    signalsRow.className = "row-3";
    [
      { dir: "gauche", label: "\u2190 Left" },
      { dir: "detresse", label: "\u26A0 Hazard" },
      { dir: "droite", label: "Right \u2192" },
    ].forEach(({ dir, label }) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "signal";
      btn.textContent = label;
      btn.addEventListener("click", () => this._callService("clignotant", { direction: dir }));
      signalsRow.appendChild(btn);
    });

    // Icon shortcuts
    const iconsGrid = document.createElement("div");
    iconsGrid.className = "icons";
    LOY_ICONS.forEach(({ id, label, symbol }) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "icon-btn";
      const sym = document.createElement("span");
      sym.className = "sym";
      sym.textContent = symbol;
      const lbl = document.createElement("span");
      lbl.textContent = label;
      btn.append(sym, lbl);
      btn.addEventListener("click", () => this._callService("afficher_icone", { icone: id }));
      iconsGrid.appendChild(btn);
    });

    // Clear / Restore animation button
    const footer = document.createElement("div");
    footer.className = "footer";
    const clearBtn = document.createElement("button");
    clearBtn.type = "button";
    clearBtn.textContent = "Restore default animation";
    clearBtn.addEventListener("click", () => this._callService("effacer"));
    footer.appendChild(clearBtn);

    card.append(header, previewWrap, inputRow, colorsRow, signalsRow, iconsGrid, footer);
    this.shadowRoot.append(style, card);
  }

  _updateState() {
    if (!this._hass || !this.shadowRoot || !this._config) {
      return;
    }

    const notifyState = this._hass.states[this._config.entity];
    const caption = this.shadowRoot.getElementById("screen-caption");
    if (caption) {
      const currentMsg = notifyState?.attributes?.message_affiche;
      caption.textContent = currentMsg ? String(currentMsg) : "Default animation";
    }

    const presenceId = this._getPresenceEntityId();
    const presenceState = presenceId ? this._hass.states[presenceId] : null;
    const badge = this.shadowRoot.getElementById("status-badge");
    if (badge) {
      if (presenceState) {
        const online = presenceState.state === "on";
        badge.textContent = online ? "In range" : "Out of range";
        badge.className = online ? "badge online" : "badge";
      } else {
        badge.textContent = notifyState?.attributes?.connecte ? "Connected" : "Idle";
        badge.className = notifyState?.attributes?.connecte ? "badge online" : "badge";
      }
    }

    const imageId = this._getImageEntityId();
    const imageState = imageId ? this._hass.states[imageId] : null;
    const imgEl = this.shadowRoot.getElementById("screen-img");
    if (imgEl && imageState?.attributes?.entity_picture) {
      const pic = imageState.attributes.entity_picture;
      if (imgEl.dataset.src !== pic) {
        imgEl.dataset.src = pic;
        imgEl.src = pic;
      }
    }
  }
}

if (!customElements.get("loy-backpack-card")) {
  customElements.define("loy-backpack-card", LoyBackpackCard);
}

window.customCards = window.customCards || [];
if (!window.customCards.some((card) => card.type === "loy-backpack-card")) {
  window.customCards.push({
    type: "loy-backpack-card",
    name: "LOY Backpack LED Matrix",
    description: "Live 64x64 screen preview, quick messages, turn signals, and pixel-art icons.",
    preview: true,
  });
}
