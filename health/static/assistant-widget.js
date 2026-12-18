"use strict";

(() => {
  const microphone = '<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="2" width="6" height="12" rx="3"/><path d="M5 10v1a7 7 0 0 0 14 0v-1M12 18v4m-3 0h6"/></svg>';
  const expandIcon = '<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M8 3H3v5m13-5h5v5M3 16v5h5m13-5v5h-5"/></svg>';
  const shrinkIcon = '<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 8h5V3m8 0v5h5M8 21v-5H3m18 0h-5v5"/></svg>';
  const widget = document.createElement("details");
  widget.className = "health-assistant";
  widget.innerHTML = `
    <summary aria-label="Assistente dell’Atlante del farmaco" aria-expanded="false">${microphone}</summary>
    <section class="health-assistant-panel" aria-label="Assistente dell’Atlante del farmaco">
      <header class="health-assistant-heading">
        <h2>Assistente dell’Atlante del farmaco</h2>
        <button type="button" class="health-assistant-expand" aria-label="Allarga assistente" title="Allarga assistente">${expandIcon}</button>
      </header>
      <ol class="health-assistant-chat" aria-label="Conversazione" aria-live="polite" hidden></ol>
      <div class="health-assistant-voice">
        <button type="button" class="health-assistant-mic" aria-pressed="false">${microphone}<span>Inizia a parlare</span></button>
        <button type="button" class="health-assistant-cancel" hidden>Annulla</button>
      </div>
      <div class="health-assistant-wave" aria-hidden="true" hidden><i></i><i></i><i></i><i></i><i></i></div>
      <p class="health-assistant-status" role="status"></p>
      <form class="health-assistant-form">
        <div class="health-assistant-composer">
          <input name="text" type="text" required maxlength="1200" aria-label="Domanda o query SQL" placeholder="Scrivi una domanda o una SELECT">
          <button type="submit">Invia</button>
        </div>
        <details class="health-assistant-options">
          <summary>Periodo e impostazioni</summary>
          <div class="health-assistant-dates">
            <label>Dal<input name="start" type="date"></label>
            <label>Al<input name="end" type="date"></label>
          </div>
          <label class="health-assistant-consent"><input name="allow_external_fallback" type="checkbox" disabled>Consenti GPT se il modello locale non risponde.</label>
          <p>Data di riferimento: 30 settembre 2026. Non inserire dati personali.</p>
        </details>
      </form>
      <div class="health-assistant-suggestions" aria-label="Domande suggerite"></div>
    </section>`;
  document.body.append(widget);

  const get = selector => widget.querySelector(selector);
  const launcher = get("summary");
  const expand = get(".health-assistant-expand");
  const chat = get(".health-assistant-chat");
  const microphoneButton = get(".health-assistant-mic");
  const cancel = get(".health-assistant-cancel");
  const wave = get(".health-assistant-wave");
  const message = get(".health-assistant-status");
  const form = get("form");
  const question = form.elements.namedItem("text");
  const send = get("button[type=submit]");
  const canRecord = Boolean(navigator.mediaDevices?.getUserMedia && window.MediaRecorder);
  const state = { accountVersion: 0, assistantVersion: 0 };
  const labels = {
    file_name: "Nome del file", row_number: "Numero di riga", loaded_at: "Data di caricamento",
    reference_date: "Data di riferimento", structure_code: "Codice della struttura",
    id: "Identificativo", atto_id: "Atto", common_name: "Denominazione comune",
    struttura_codice: "Codice struttura", indicazione_codice: "Codice indicazione",
    area: "Area terapeutica", data_inizio: "Data di inizio", data_fine: "Data di fine",
    file_origine: "File di origine",
  };
  const examples = {
    piani: "Mostra il riepilogo dei piani",
    centri: "In quali strutture della Campania sono documentate autorizzazioni per il principio attivo cabozantinib?",
  };
  let answerRequest;
  let capture;
  let stopped = 0;
  let speechPhase = "idle";
  let preferencesLoaded = false;

  function el(tag, text, className) {
    const node = document.createElement(tag);
    if (text !== undefined) node.textContent = text;
    if (className) node.className = className;
    return node;
  }

  function link(text, href) {
    const node = el("a", text);
    node.href = href;
    return node;
  }

  function button(text, action) {
    const node = el("button", text);
    node.type = "button";
    node.addEventListener("click", async () => {
      try { await action(); }
      catch (error) { if (widget.open && error.name !== "AbortError") message.textContent = error.message; }
    });
    return node;
  }

  function csrf() {
    const cookie = document.cookie.split("; ").find(item => item.startsWith("health_csrf="));
    return cookie ? decodeURIComponent(cookie.slice("health_csrf=".length)) : "";
  }

  async function api(path, method = "GET", data, signal) {
    const headers = data === undefined ? {} : { "Content-Type": "application/json", "X-CSRF-Token": csrf() };
    const response = await fetch(path, { method, headers, signal, body: data === undefined ? undefined : JSON.stringify(data) });
    const result = await response.json().catch(() => ({}));
    if (!response.ok) {
      const error = new Error(typeof result.detail === "string" ? result.detail : "Richiesta non riuscita. Riprova tra poco.");
      error.status = response.status;
      throw error;
    }
    return result;
  }

  function setSpeech(phase) {
    speechPhase = phase;
    widget.dataset.phase = phase;
    const recording = phase === "recording";
    microphoneButton.disabled = !canRecord || Boolean(answerRequest) || phase === "starting" || phase === "transcribing";
    microphoneButton.setAttribute("aria-pressed", String(recording));
    microphoneButton.querySelector("span").textContent = recording ? "Invia adesso" : "Inizia a parlare";
    cancel.hidden = phase === "idle" && !answerRequest;
    wave.hidden = !recording;
    send.disabled = Boolean(answerRequest) || phase !== "idle";
  }

  function suggestions(items) {
    const target = get(".health-assistant-suggestions");
    target.replaceChildren(...items.map(text => button(text, () => {
      question.value = text;
      send.textContent = "Invia";
      question.focus();
    })));
  }

  const directSQL = /^\s*SELECT\b/i;
  const sqlTokens = /'(?:''|[^'])*'|"(?:""|[^"])*"|:[a-z_][\w$#]*|\b(?:SELECT|DISTINCT|FROM|WHERE|GROUP\s+BY|HAVING|ORDER\s+BY|ASC|DESC|FETCH\s+FIRST|ROWS?\s+ONLY|AS|IN|IS|NULL|LIKE|BETWEEN|AND|OR|NOT|CASE|WHEN|THEN|ELSE|END|COUNT|SUM|AVG|MIN|MAX|ROUND|COALESCE|NULLIF|LOWER|UPPER|ABS)\b|\b\d+(?:\.\d+)?\b/gi;

  function sqlBlock(sql) {
    const block = el("pre", undefined, "health-assistant-sql");
    block.tabIndex = 0;
    block.setAttribute("aria-label", "Query SQL");
    const code = el("code");
    let offset = 0;
    for (const { 0: token, index } of sql.matchAll(sqlTokens)) {
      code.append(sql.slice(offset, index));
      const kind = token.startsWith("'") || /^\d/.test(token) ? "literal"
        : token.startsWith(":") ? "parameter"
        : token.startsWith('"') ? "identifier" : "keyword";
      code.append(el("span", token, "health-assistant-sql-" + kind));
      offset = index + token.length;
    }
    code.append(sql.slice(offset));
    block.append(code);
    return block;
  }

  function addTurn(author, text) {
    const turn = el("li");
    turn.dataset.author = author;
    turn.append(el("strong", author === "utente" ? "Tu" : "Assistente"),
      author === "utente" && directSQL.test(text) ? sqlBlock(text) : el("p", text));
    chat.append(turn);
    chat.hidden = false;
    chat.scrollTop = chat.scrollHeight;
    return turn;
  }

  function columnLabel(column) {
    return labels[column] || column.replaceAll("_", " ");
  }

  function evidenceValue(column, value) {
    if (column === "atto_id" && Number.isInteger(Number(value)) && Number(value) > 0) {
      return link("Atto " + value, "/api/atti/" + Number(value) + "/documento");
    }
    return value == null ? "Non disponibile" : String(value);
  }

  function evidenceCards(rows, columns) {
    const list = el("ol", undefined, "health-assistant-results");
    list.setAttribute("aria-label", "Risultati");
    rows.forEach((row, index) => {
      const card = el("li");
      const title = row.struttura || row.denominazione || row.nome;
      card.append(el("h3", title || "Risultato " + (index + 1)));
      const fields = el("dl");
      for (const column of columns) {
        if (title && ["struttura", "denominazione", "nome"].includes(column) && row[column] === title) continue;
        const value = el("dd");
        value.append(evidenceValue(column, row[column]));
        fields.append(el("dt", columnLabel(column)), value);
      }
      card.append(fields);
      list.append(card);
    });
    return list;
  }

  function evidenceTable(rows, columns) {
    const wrapper = el("div", undefined, "health-assistant-evidence");
    wrapper.tabIndex = 0;
    wrapper.setAttribute("role", "region");
    wrapper.setAttribute("aria-label", "Tabella dei risultati scorrevole");
    const table = el("table");
    const heading = table.createTHead().insertRow();
    for (const column of columns) {
      const cell = el("th", columnLabel(column));
      cell.scope = "col";
      heading.append(cell);
    }
    const body = table.createTBody();
    for (const row of rows) {
      const tr = body.insertRow();
      for (const column of columns) {
        tr.insertCell().append(evidenceValue(column, row[column]));
      }
    }
    wrapper.append(table);
    return wrapper;
  }

  async function previewSQL(text, version, signal) {
    const proposal = await api("/api/analyst/generate", "POST", { text }, signal);
    const current = () => version === state.assistantVersion && widget.open;
    if (!current()) return;
    const turn = addTurn("assistente", "Anteprima SQL · senza LLM");
    const result = el("div", undefined, "health-assistant-sql-result");
    const execute = button("Esegui su Oracle", async () => {
      if (!current()) return;
      execute.disabled = true;
      try {
        const response = await api("/api/analyst/execute", "POST", { ticket: proposal.ticket });
        if (!current()) return;
        const rows = response.rows ?? [];
        result.replaceChildren(el("p", response.has_more
          ? "Prime 100 righe del risultato."
          : rows.length ? `${rows.length} righe restituite.` : "La query non ha trovato righe."));
        if (rows.length) result.append(evidenceTable(rows, Object.keys(rows[0])));
        chat.scrollTop = chat.scrollHeight;
      } finally {
        if (current()) execute.disabled = false;
      }
    });
    turn.append(sqlBlock(proposal.sql));
    if (Object.keys(proposal.parameters).length) {
      const parameters = el("details");
      parameters.append(el("summary", "Parametri SQL"), el("pre", JSON.stringify(proposal.parameters, null, 2)));
      turn.append(parameters);
    }
    turn.append(execute, result);
    message.textContent = "";
    chat.scrollTop = chat.scrollHeight;
  }

  async function ask(text, automatic = false) {
    if (!text || answerRequest) return;
    stopPlayback();
    const version = ++state.assistantVersion;
    const controller = new AbortController();
    answerRequest = controller;
    setSpeech("idle");
    const data = Object.fromEntries(new FormData(form));
    data.text = text;
    data.allow_external_fallback = data.allow_external_fallback === "on";
    for (const key of ["start", "end"]) if (!data[key]) data[key] = null;
    addTurn("utente", text);
    question.value = "";
    send.textContent = "Invia";
    message.textContent = directSQL.test(text) ? "Controllo la SELECT…" : "Cerco nei dati dell’Atlante del farmaco…";
    try {
      if (directSQL.test(text)) {
        await previewSQL(text, version, controller.signal);
        return;
      }
      const result = await api("/api/assistant/ask", "POST", data, controller.signal);
      if (version !== state.assistantVersion || !widget.open) return;
      const turn = addTurn("assistente", result.answer);
      message.textContent = "";
      if (result.intent === "regional_act_count" && result.provider === "catalogo_locale" && result.sql) {
        turn.append(el("p", "Vista Oracle · query predefinita · nessuna chiamata al modello"));
      }
      if (result.rows?.length || result.sql) {
        const detail = el("details");
        detail.append(el("summary", "Dati, interrogazione e fonti"));
        if (result.rows?.length) {
          const columns = Object.keys(result.rows[0]);
          detail.append(
            el("p", "Scorri la tabella per vedere tutte le righe e le colonne.", "health-assistant-table-hint"),
            evidenceTable(result.rows, columns),
            evidenceCards(result.rows, columns),
          );
        }
        if (result.sql) detail.append(sqlBlock(result.sql));
        if (result.scope) detail.append(el("p", result.scope));
        detail.append(link("Fonti dei dati", "/#fonti"));
        turn.append(detail);
      }
      if (csrf()) {
        turn.append(button("Salva la domanda", async () => {
          await api("/api/portal/saved", "POST", {
            kind: "question", label: data.text.slice(0, 200), payload: { text: data.text },
          });
          message.textContent = "Domanda salvata.";
        }));
        const voice = localItalianVoice();
        if (voice) {
          const read = () => readOnDevice(readableAnswer(result), voice);
          turn.append(button("Ascolta · voce del dispositivo", read));
          if (automatic) read();
        }
        if (result.speech_ticket) playAnswer(result.speech_ticket, turn, data, result.answer);
      }
      suggestions(result.suggestions || []);
      chat.scrollTop = chat.scrollHeight;
    } catch (error) {
      if (version !== state.assistantVersion || error.name === "AbortError") return;
      message.textContent = error.message;
      if (error.status === 401) message.append(" ", link("Accedi all’Atlante del farmaco", "/workspace#personal"));
    } finally {
      if (answerRequest === controller) {
        answerRequest = null;
        setSpeech("idle");
      }
    }
  }

let currentAudio = null;
let currentAudioUrl = null;
let playbackController = null;
let deviceSpeech = null;

function localItalianVoice() {
  return window.speechSynthesis?.getVoices().find(voice =>
    voice.localService && /^it(?:-|$)/i.test(voice.lang)
  );
}

function readableAnswer(result) {
  if (result.spoken_answer) return result.spoken_answer;
  if (result.intent === "authorizations") {
    const names = [...new Set((result.rows || []).map(row => row.struttura).filter(Boolean))].slice(0, 3);
    if (names.length) {
      const date = result.reference_date && new Date(result.reference_date);
      const day = date && !Number.isNaN(date.valueOf())
        ? new Intl.DateTimeFormat("it-IT", { dateStyle: "long", timeZone: "UTC" }).format(date)
        : "";
      return `${day ? `Al ${day}, tra` : "Tra"} le strutture documentate: ${names.join(", ")}. Per il dettaglio consulta Percorsi sull’Atlante del farmaco.`;
    }
  }
  return result.answer;
}

function readOnDevice(text, voice) {
  stopPlayback();
  const utterance = new SpeechSynthesisUtterance(text);
  utterance.voice = voice;
  utterance.lang = voice.lang;
  deviceSpeech = utterance;
  utterance.onend = () => {
    if (deviceSpeech === utterance) deviceSpeech = null;
  };
  utterance.onerror = () => {
    if (deviceSpeech !== utterance) return;
    deviceSpeech = null;
    message.textContent = "La lettura automatica non è partita. Premi Ascolta per riprovare.";
  };
  window.speechSynthesis.speak(utterance);
}
function stopPlayback() {
  if (deviceSpeech) {
    deviceSpeech = null;
    window.speechSynthesis.cancel();
  }
  playbackController?.abort();
  playbackController = null;
  if (currentAudio) {
    currentAudio.pause();
    currentAudio.remove();
    currentAudio = null;
  }
  if (currentAudioUrl) {
    URL.revokeObjectURL(currentAudioUrl);
    currentAudioUrl = null;
  }
}

function playAnswer(ticket, target, question, answer) {
  const answerVersion = state.assistantVersion;
  const status = el("p", "", "muted");
  status.setAttribute("role", "status");
  let audio = null;
  const play = button("Ascolta · voce sintetica autorizzata", async () => {
    const ownerVersion = state.accountVersion;
    const current = () => widget.open &&
      state.accountVersion === ownerVersion && state.assistantVersion === answerVersion;
    play.disabled = true;
    try {
      const account = await api("/api/portal/me");
      if (account?.demo_mode) throw new Error("La lettura vocale richiede un account personale.");
      if (!current()) return;
      if (!audio || audio !== currentAudio) {
        stopPlayback();
        const controller = new AbortController();
        playbackController = controller;
        const active = () => current() && playbackController === controller;
        status.textContent = "Preparo la voce. Una nuova frase può richiedere fino a due minuti e mezzo.";
        const requestAudio = () => fetch("/api/voice/speak", {
          method: "POST", credentials: "same-origin", signal: controller.signal,
          headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf() },
          body: JSON.stringify({ ticket }),
        });
        let response = await requestAudio();
        if (response.status === 422 && question) {
          status.textContent = "Aggiorno la risposta scaduta prima di preparare la voce…";
          const refreshed = await api("/api/assistant/ask", "POST",
            { ...question, allow_external_fallback: false }, controller.signal);
          if (!active()) return;
          if (refreshed.answer !== answer || !refreshed.speech_ticket)
            throw new Error("La risposta è cambiata. Ripeti la domanda per ascoltare i dati aggiornati.");
          ticket = refreshed.speech_ticket;
          response = await requestAudio();
        }
        if (!response.ok) {
          const error = await response.json().catch(() => ({}));
          throw new Error(error.detail || `Voce non disponibile (${response.status}). Riprova tra poco.`);
        }
        if (!response.headers.get("Content-Type")?.startsWith("audio/wav"))
          throw new Error("Il server non ha restituito un audio valido. Riprova tra poco.");
        const blob = await response.blob();
        if (!active()) return;
        currentAudioUrl = URL.createObjectURL(blob);
        audio = document.createElement("audio");
        audio.controls = true;
        audio.setAttribute("aria-label", "Risposta vocale sintetica autorizzata");
        audio.src = currentAudioUrl;
        target.append(audio);
        currentAudio = audio;
      }
      if (!current()) return;
      if (audio.ended) audio.currentTime = 0;
      try {
        await audio.play();
        if (current()) status.textContent = "Puoi riascoltare questo audio senza generarlo di nuovo.";
      } catch (error) {
        if (!current()) return;
        if (error.name !== "NotAllowedError") throw error;
        status.textContent = "Audio pronto. Il browser richiede un altro tocco: premi ▶ sul lettore qui sotto.";
      }
    } catch (error) {
      if (error.name === "AbortError" || !current()) return;
      status.textContent = error.message;
      if (audio === currentAudio) stopPlayback();
    } finally {
      play.disabled = false;
      play.textContent = audio && audio === currentAudio
        ? "Riascolta · voce sintetica autorizzata" : "Ascolta · voce sintetica autorizzata";
    }
  });
  target.append(play, status);
}

  function monitorSpeech(stream, onSilence) {
    const Context = window.AudioContext || window.webkitAudioContext;
    if (!Context) return () => {};
    const audio = new Context();
    const analyzer = audio.createAnalyser();
    analyzer.fftSize = 1024;
    audio.createMediaStreamSource(stream).connect(analyzer);
    const sample = new Float32Array(analyzer.fftSize);
    let voiceFrames = 0;
    let lastVoice = 0;
    const timer = setInterval(() => {
      analyzer.getFloatTimeDomainData(sample);
      const volume = Math.sqrt(sample.reduce((sum, value) => sum + value * value, 0) / sample.length);
      const now = performance.now();
      if (volume >= 0.025) {
        voiceFrames++;
        lastVoice = now;
      } else if (voiceFrames >= 3 && now - lastVoice >= 950) onSilence();
    }, 75);
    audio.resume().catch(() => {});
    return () => { clearInterval(timer); audio.close().catch(() => {}); };
  }

  function releaseCapture(active) {
    clearTimeout(active.timer);
    active.stopMonitor?.();
    active.stopMonitor = null;
    active.stream?.getTracks().forEach(track => track.stop());
  }

  function cancelTurn(clear = false) {
    stopped++;
    if (capture) {
      const active = capture;
      capture = null;
      active.controller.abort();
      if (active.recorder?.state === "recording") active.recorder.stop();
      releaseCapture(active);
    }
    ++state.assistantVersion;
    answerRequest?.abort();
    answerRequest = null;
    stopPlayback();
    setSpeech("idle");
    message.replaceChildren();
    if (clear) {
      ++state.accountVersion;
      chat.replaceChildren();
      chat.hidden = true;
      question.value = "";
    }
  }

  async function startMicrophone() {
    if (speechPhase === "recording") {
      capture.recorder.stop();
      return;
    }
    if (speechPhase !== "idle" || answerRequest) return;
    if (!csrf()) {
      message.replaceChildren("Per usare la voce, ", link("accedi all’Atlante del farmaco", "/workspace#personal"), ".");
      return;
    }
    const active = { controller: new AbortController() };
    capture = active;
    const version = stopped;
    stopPlayback();
    setSpeech("starting");
    message.textContent = "Attivo il microfono…";
    try {
      const account = await api("/api/portal/me", "GET", undefined, active.controller.signal);
      if (account.demo_mode) throw new Error("Per usare la voce accedi con un account personale.");
      if (capture !== active) return;
      active.stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
      if (capture !== active || version !== stopped) {
        releaseCapture(active);
        return;
      }
      const chunks = [];
      const recorder = new MediaRecorder(active.stream);
      active.recorder = recorder;
      recorder.addEventListener("dataavailable", event => { if (event.data.size) chunks.push(event.data); });
      recorder.addEventListener("error", () => {
        if (capture !== active) return;
        cancelTurn();
        message.textContent = "Registrazione non disponibile. Puoi scrivere la domanda.";
      }, { once: true });
      recorder.addEventListener("stop", async () => {
        releaseCapture(active);
        if (capture !== active) return;
        setSpeech("transcribing");
        message.textContent = "Trascrivo la domanda…";
        try {
          const blob = new Blob(chunks, { type: recorder.mimeType });
          if (!blob.size || blob.size > 3_000_000) throw new Error("Audio vuoto o troppo grande.");
          const content = await new Promise((resolve, reject) => {
            const reader = new FileReader();
            reader.onload = () => resolve(String(reader.result).split(",")[1]);
            reader.onerror = () => reject(new Error("Lettura della registrazione non riuscita."));
            reader.readAsDataURL(blob);
          });
          if (capture !== active) return;
          const result = await api("/api/voice/transcribe", "POST", { content_base64: content }, active.controller.signal);
          if (capture !== active) return;
          const text = result.text.trim().slice(0, question.maxLength);
          if (!text) throw new Error("Non ho riconosciuto una domanda. Riprova o scrivila.");
          capture = null;
          setSpeech("idle");
          await ask(text, true);
        } catch (error) {
          if (capture === active) {
            capture = null;
            setSpeech("idle");
            message.textContent = error.message;
          }
        }
      }, { once: true });
      recorder.start();
      setSpeech("recording");
      message.textContent = "Ti ascolto. Quando ti fermi, invio la domanda.";
      const finish = () => { if (recorder.state === "recording") recorder.stop(); };
      active.timer = setTimeout(finish, 44_000);
      try { active.stopMonitor = monitorSpeech(active.stream, finish); }
      catch { message.textContent = "Ti ascolto. Premi «Invia adesso» quando hai finito."; }
    } catch (error) {
      releaseCapture(active);
      if (capture !== active) return;
      capture = null;
      setSpeech("idle");
      if (error.status === 401) message.replaceChildren(link("Accedi per usare il microfono", "/workspace#personal"));
      else message.textContent = error.name === "NotAllowedError" ? "Consenti l’accesso al microfono oppure scrivi la domanda." : error.message;
    }
  }

  function openAssistant(text) {
    widget.open = true;
    if (text) { question.value = text; question.focus(); }
  }

  const syncLocation = () => {
    if (location.hash === "#assistant") openAssistant(examples[new URLSearchParams(location.search).get("esempio")]);
  };
  widget.addEventListener("toggle", () => {
    launcher.setAttribute("aria-expanded", String(widget.open));
    if (!widget.open) { cancelTurn(); return; }
    if (!preferencesLoaded) {
      api("/api/assistant/status").then(result => {
        form.elements.namedItem("allow_external_fallback").disabled = !result.external_fallback_configured;
        preferencesLoaded = true;
      }).catch(() => {});
    }
  });
  document.addEventListener("click", event => {
    const anchor = event.target.closest("a[href]");
    if (anchor && anchor.origin === location.origin && anchor.pathname === "/workspace" && anchor.hash === "#assistant" &&
      event.button === 0 && !event.metaKey && !event.ctrlKey && !event.shiftKey && !event.altKey) {
      event.preventDefault();
      openAssistant(examples[new URL(anchor.href).searchParams.get("esempio")]);
      return;
    }
    if (anchor && widget.contains(anchor) && anchor.pathname === "/workspace" && anchor.hash === "#personal") {
      widget.open = false;
      return;
    }
    if (widget.open && !event.composedPath().includes(widget) && !event.target.closest("dialog")) widget.open = false;
  });
  widget.addEventListener("keydown", event => {
    if (event.key === "Escape" && widget.open) {
      event.preventDefault();
      widget.open = false;
      launcher.focus();
    }
  });
  expand.addEventListener("click", () => {
    const expanded = widget.dataset.expanded !== "true";
    widget.dataset.expanded = String(expanded);
    expand.innerHTML = expanded ? shrinkIcon : expandIcon;
    const label = expanded ? "Riduci assistente" : "Allarga assistente";
    expand.setAttribute("aria-label", label);
    expand.title = label;
  });
  question.addEventListener("input", () => {
    send.textContent = directSQL.test(question.value) ? "Anteprima SQL" : "Invia";
  });
  form.addEventListener("submit", event => {
    event.preventDefault();
    if (speechPhase === "idle") void ask(question.value.trim());
  });
  microphoneButton.addEventListener("click", startMicrophone);
  cancel.addEventListener("click", () => {
    cancelTurn();
    message.textContent = "Richiesta annullata.";
  });
  window.addEventListener("hashchange", syncLocation);
  window.addEventListener("pagehide", () => cancelTurn(true));
  window.addEventListener("health-account-change", () => cancelTurn(true));
  window.healthAssistant = { open: openAssistant, reset: () => cancelTurn(true) };
  suggestions(["Quali centri sono autorizzati per ivosidenib?", "Ciao"]);
  setSpeech("idle");
  syncLocation();
})();
