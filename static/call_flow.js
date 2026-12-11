/**
 * Pure JavaScript Hands-Free Call Mode state machine (no DOM dependencies).
 *
 * Cycle:
 *   SPEAKING_BUYER -> LISTENING_REPLY -> SPEAKING_READBACK
 *   -> [LISTENING_CHOICE if confusable twin] -> ASKING_SEND -> LISTENING_SEND
 *   -> SENDING -> (next buyer message OR ENDED)
 *
 * Enforces strict half-duplex: abortListen() runs before every speak(),
 * and listen() only starts after speak() settles.
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) {
    module.exports = factory();
  } else {
    root.CallFlow = factory();
  }
})(typeof self !== "undefined" ? self : this, function () {
  const CALL_STATES = {
    IDLE: "IDLE",
    SPEAKING_BUYER: "SPEAKING_BUYER",
    LISTENING_REPLY: "LISTENING_REPLY",
    SPEAKING_READBACK: "SPEAKING_READBACK",
    LISTENING_CHOICE: "LISTENING_CHOICE",
    ASKING_SEND: "ASKING_SEND",
    LISTENING_SEND: "LISTENING_SEND",
    SENDING: "SENDING",
    ENDED: "ENDED",
  };

  // All new Indian-language voice prompts here are marked "needs native review" in CHANGES.md.
  const CALL_PROMPTS = {
    hi: {
      buyerFallback: "नया ग्राहक संदेश आया है। कृपया अपना जवाब बोलें।",
      reprompt: "आवाज़ नहीं आई, कृपया दोबारा बोलें।",
      askSend: "क्या यह संदेश ग्राहक को भेजें? हाँ या नहीं बोलें।",
      reaskEdit: "ठीक है, कृपया अपना नया या बदला हुआ जवाब बोलें।",
      sentNext: "संदेश भेज दिया गया। अब अगले ग्राहक का संदेश सुनें।",
      sentDone: "संदेश भेज दिया गया। कॉल समाप्त हुई, धन्यवाद।",
      endedSilence: "कोई जवाब नहीं मिला। कॉल समाप्त की जा रही है।",
      endedStopped: "कॉल रोक दी गई है।",
      clarifyRetry: "कृपया उत्पाद, संख्या और कीमत साफ़ शब्दों में बोलें।",
    },
    mr: {
      buyerFallback: "नवीन ग्राहकाचा संदेश आला आहे. कृपया तुमचे उत्तर बोला.",
      reprompt: "आवाज ऐकू आला नाही, कृपया पुन्हा बोला.",
      askSend: "हा संदेश ग्राहकाला पाठवू का? हो किंवा नाही बोला.",
      reaskEdit: "ठीक आहे, कृपया नवीन किंवा बदललेले उत्तर बोला.",
      sentNext: "संदेश पाठवला आहे. आता पुढील ग्राहकाचा संदेश ऐका.",
      sentDone: "संदेश पाठवला आहे. कॉल समाप्त झाला, धन्यवाद.",
      endedSilence: "प्रतिसाद मिळाला नाही. कॉल बंद करत आहोत.",
      endedStopped: "कॉल थांबवला आहे.",
      clarifyRetry: "कृपया वस्तू, संख्या आणि किंमत स्पष्ट बोला.",
    },
    hr: {
      buyerFallback: "नया ग्राहक का संदेश आया सै। अपणा जवाब बोलो।",
      reprompt: "आवाज कोनी आई, कृपया फेर तै बोलो।",
      askSend: "के यो संदेश ग्राहक नै भेज दूँ? हाँ या ना बोलो।",
      reaskEdit: "ठीक सै, फेर तै अपणा बदलया जवाब बोलो।",
      sentNext: "संदेश भेज दिया सै। इब अगले ग्राहक की बात सुणो।",
      sentDone: "संदेश भेज दिया सै। कॉल बंद हो गई, धन्यवाद।",
      endedSilence: "कोए जवाब कोनी मिल्या। कॉल बंद करी जा रही सै।",
      endedStopped: "कॉल रोक दी सै।",
      clarifyRetry: "कृपया सामान, गिनती अर भाव साफ बोलो।",
    },
    gu: {
      buyerFallback: "નવા ગ્રાહકનો સંદેશ આવ્યો છે. કૃપા કરીને તમારો જવાબ બોલો.",
      reprompt: "અવાજ સંભળાયો નહીં, કૃપા કરીને ફરીથી બોલો.",
      askSend: "શું આ સંદેશ ગ્રાહકને મોકલીએ? હા કે ના બોલો.",
      reaskEdit: "બરાબર, કૃપા કરીને તમારો સુધારેલો જવાબ બોલો.",
      sentNext: "સંદેશ મોકલાઈ ગયો છે. હવે આગળનો સંદેશ સાંભળો.",
      sentDone: "સંદેશ મોકલાઈ ગયો છે. કૉલ સમાપ્ત થયો, આભાર.",
      endedSilence: "કોઈ જવાબ મળ્યો નથી. કૉલ બંધ કરી રહ્યા છીએ.",
      endedStopped: "કૉલ રોકી દેવામાં આવ્યો છે.",
      clarifyRetry: "કૃપા કરીને માલ, જથ્થો અને ભાવ સ્પષ્ટ બોલો.",
    },
  };

  const STOP_WORDS = [
    "ruko", "ruk", "rukiye", "band karo", "stop", "cancel", "end call",
    "रुक", "रुको", "रुकिए", "थांबा", "रोको", "બંઘ", "રોકો",
  ];

  const YES_WORDS = [
    "haan", "han", "ha", "theek", "thik", "yes", "yeah", "ok", "okay", "confirm", "send", "bhej", "bhejo",
    "हाँ", "हां", "ठीक", "सही", "भेज", "भेजो", "पक्का",
    "हो", "होय", "बरोबर", "पाठवा",
    "હા", "બરાબર", "ઠીક", "મોકલ", "મોકલો",
  ];

  const NO_WORDS = [
    "nahi", "nahin", "na", "no", "nope", "mat", "change", "edit", "badlo",
    "नहीं", "नही", "ना", "मत", "बदलो",
    "नाही", "नको", "बदला",
    "ના", "નહીં", "ના પાડું",
    "कोनी",
  ];

  const TWIN_WORDS = {
    13: ["13", "thirteen", "terah", "tera", "तेरह", "तेरा", "તેર"],
    30: ["30", "thirty", "tees", "तीस", "ત્રીસ"],
    14: ["14", "fourteen", "chaudah", "chauda", "chaud", "चौदह", "चौदा", "ચૌદ"],
    40: ["40", "forty", "chalis", "chaalis", "चालीस", "चाळीस", "ચાલીસ"],
    15: ["15", "fifteen", "pandrah", "pandhra", "pandra", "pandar", "पंद्रह", "पंधरा", "પંદર"],
    50: ["50", "fifty", "pachas", "pachaas", "pannas", "पचास", "पन्नास", "પચાસ"],
    16: ["16", "sixteen", "solah", "sola", "sol", "सोलह", "सोळा", "સોળ"],
    60: ["60", "sixty", "saath", "sath", "साठ", "સાઠ"],
    17: ["17", "seventeen", "satrah", "satra", "सत्रह", "सतरा", "સત્તર"],
    70: ["70", "seventy", "sattar", "sitter", "सत्तर", "સિત્તેર"],
    18: ["18", "eighteen", "atharah", "athra", "adhar", "अठारह", "अठरा", "અઢાર"],
    80: ["80", "eighty", "assi", "ainshi", "ensi", "अस्सी", "ऐंशी", "એંસી"],
    19: ["19", "nineteen", "unnis", "ekonis", "ognis", "उन्नीस", "एकोणीस", "ઓગણીસ"],
    90: ["90", "ninety", "nabbe", "navvad", "nevu", "नब्बे", "नव्वद", "નેવું"],
  };

  function tokenize(text) {
    return String(text || "")
      .toLowerCase()
      .split(/[\s,.!?।"'():;]+/)
      .filter(Boolean);
  }

  function isStopCommand(text) {
    const clean = String(text || "").toLowerCase().trim();
    if (!clean) return false;
    const tokens = tokenize(clean);
    return STOP_WORDS.some((w) => (w.includes(" ") ? clean.includes(w) : tokens.includes(w)));
  }

  function classifyYesNo(text) {
    const clean = String(text || "").toLowerCase().trim();
    if (!clean) return null;
    const tokens = tokenize(clean);
    const hasYes = YES_WORDS.some((w) => tokens.includes(w));
    const hasNo = NO_WORDS.some((w) => tokens.includes(w));
    if (hasYes && !hasNo) return "yes";
    if (hasNo && !hasYes) return "no";
    return null;
  }

  function matchChoiceNumber(text, valA, valB) {
    const clean = String(text || "").toLowerCase().trim();
    if (!clean) return null;
    const tokens = tokenize(clean);
    const hit = (val) => {
      const words = TWIN_WORDS[Number(val)] || [String(val)];
      return words.some((w) => tokens.includes(w) || clean.includes(w));
    };
    const hitA = hit(valA);
    const hitB = hit(valB);
    if (hitA && !hitB) return valA;
    if (hitB && !hitA) return valB;
    return null;
  }

  class CallFlowMachine {
    constructor(deps = {}) {
      this.deps = deps;
      this.lang = deps.lang && CALL_PROMPTS[deps.lang] ? deps.lang : "hi";
      this.silenceTimeoutMs = Number.isFinite(deps.silenceTimeoutMs) ? deps.silenceTimeoutMs : 8000;
      this.maxRetries = Number.isFinite(deps.maxRetries) ? deps.maxRetries : 2;

      this.state = CALL_STATES.IDLE;
      this.running = false;
      this.stopped = false;
      this.stopReason = null;
      this.silentRetries = 0;
      this.micActive = false;
      this.ttsActive = false;
      this.halfDuplexViolations = 0;
      this.caption = "";
      this.lastHeard = "";
      this.currentDraft = null;
      this.history = [];
    }

    _prompts() {
      return CALL_PROMPTS[this.lang] || CALL_PROMPTS.hi;
    }

    _emit() {
      if (typeof this.deps.onStateChange === "function") {
        this.deps.onStateChange(this.getSnapshot());
      }
    }

    _setState(nextState, caption) {
      this.state = nextState;
      if (typeof caption === "string") {
        this.caption = caption;
      }
      this.history.push(nextState);
      this._emit();
    }

    getSnapshot() {
      return {
        state: this.state,
        running: this.running,
        stopped: this.stopped,
        stopReason: this.stopReason,
        silentRetries: this.silentRetries,
        micActive: this.micActive,
        ttsActive: this.ttsActive,
        halfDuplexViolations: this.halfDuplexViolations,
        caption: this.caption,
        lastHeard: this.lastHeard,
        draft: this.currentDraft,
      };
    }

    async _abortMicStrict() {
      if (this.micActive && typeof this.deps.abortListen === "function") {
        try {
          await this.deps.abortListen();
        } catch {}
      }
      this.micActive = false;
    }

    async _speakHalfDuplex(nextState, text) {
      if (this.stopped) return;
      await this._abortMicStrict();
      if (this.micActive) this.halfDuplexViolations += 1;
      this._setState(nextState, text);
      this.ttsActive = true;
      this._emit();
      try {
        if (typeof this.deps.speak === "function") {
          await this.deps.speak(text, this.lang);
        }
      } finally {
        this.ttsActive = false;
        this._emit();
      }
    }

    async _listenWithSilence(listenState, promptLabel) {
      if (this.stopped) return null;
      if (this.ttsActive && typeof this.deps.stopSpeak === "function") {
        try {
          await this.deps.stopSpeak();
        } catch {}
        this.ttsActive = false;
      }
      if (this.ttsActive) this.halfDuplexViolations += 1;
      this._setState(listenState, promptLabel);
      this.micActive = true;
      this._emit();
      try {
        if (typeof this.deps.listen !== "function") return null;
        const heard = await this.deps.listen({
          state: listenState,
          lang: this.lang,
          timeoutMs: this.silenceTimeoutMs,
        });
        const clean = typeof heard === "string" ? heard.trim() : "";
        if (clean) {
          this.lastHeard = clean;
          this._emit();
        }
        return clean || null;
      } finally {
        this.micActive = false;
        this._emit();
      }
    }

    async _end(reason, spokenMessage) {
      if (this.stopped && this.state === CALL_STATES.ENDED) return this.getSnapshot();
      this.stopped = true;
      this.running = false;
      this.stopReason = reason;
      await this._abortMicStrict();
      if (spokenMessage && typeof this.deps.speak === "function") {
        this.ttsActive = true;
        this._setState(CALL_STATES.ENDED, spokenMessage);
        try {
          await this.deps.speak(spokenMessage, this.lang);
        } catch {}
        this.ttsActive = false;
      } else {
        this._setState(CALL_STATES.ENDED, spokenMessage || "Call ended.");
      }
      this._emit();
      return this.getSnapshot();
    }

    async stop(reason = "user_stopped") {
      return this._end(reason, this._prompts().endedStopped);
    }

    async _listenRetryLoop(listenState, label, repromptSpeech) {
      while (!this.stopped) {
        const heard = await this._listenWithSilence(listenState, label);
        if (this.stopped) return null;
        if (heard && isStopCommand(heard)) {
          await this._end("stop_word", this._prompts().endedStopped);
          return null;
        }
        if (heard) {
          this.silentRetries = 0;
          return heard;
        }
        this.silentRetries += 1;
        if (this.silentRetries > this.maxRetries) {
          await this._end("silence_limit", this._prompts().endedSilence);
          return null;
        }
        await this._speakHalfDuplex(CALL_STATES.SPEAKING_READBACK, repromptSpeech);
      }
      return null;
    }

    async start(initialBuyerSummary) {
      this.running = true;
      this.stopped = false;
      this.stopReason = null;
      this.silentRetries = 0;
      this.halfDuplexViolations = 0;
      this.history = [];

      const P = this._prompts();
      let buyerSummary = (initialBuyerSummary || "").trim() || P.buyerFallback;

      while (!this.stopped) {
        // 1. Speak buyer summary (strict half-duplex: mic OFF)
        await this._speakHalfDuplex(CALL_STATES.SPEAKING_BUYER, buyerSummary);
        if (this.stopped) break;

        // 2. Reply & verification inner loop (loops back if artisan says "no" to edit)
        let advanceToNextBuyer = false;
        let replyPrompt = "Listening for your reply...";

        while (!this.stopped && !advanceToNextBuyer) {
          const reply = await this._listenRetryLoop(
            CALL_STATES.LISTENING_REPLY,
            replyPrompt,
            `${P.reprompt} ${P.clarifyRetry}`
          );
          if (this.stopped || !reply) break;

          const draft = await this.deps.draftFromTranscript(reply, {
            previousDraft: this.currentDraft,
            lang: this.lang,
          });
          if (this.stopped) break;

          if (!draft || draft.needs_clarification) {
            const msg = (draft && (draft.local_readback || draft.hindi_readback)) || P.clarifyRetry;
            await this._speakHalfDuplex(CALL_STATES.SPEAKING_READBACK, msg);
            replyPrompt = msg;
            continue;
          }

          this.currentDraft = draft;
          const readback = draft.local_readback || draft.hindi_readback || "";

          // 3. Read back terms (or verification mismatch warning)
          if (draft.verification && draft.verification.verified === false) {
            const warn = draft.verification.spoken_warning || readback;
            await this._speakHalfDuplex(CALL_STATES.SPEAKING_READBACK, warn);
            replyPrompt = warn;
            continue;
          }

          await this._speakHalfDuplex(CALL_STATES.SPEAKING_READBACK, readback);
          if (this.stopped) break;

          // 4. Forced-choice question if confusable twin detected
          if (Array.isArray(draft.confirm_choices) && draft.confirm_choices.length > 0) {
            const choice = draft.confirm_choices[0];
            while (!this.stopped) {
              await this._speakHalfDuplex(CALL_STATES.SPEAKING_READBACK, choice.spoken_question);
              if (this.stopped) break;
              const choiceHeard = await this._listenRetryLoop(
                CALL_STATES.LISTENING_CHOICE,
                choice.spoken_question,
                `${P.reprompt} ${choice.spoken_question}`
              );
              if (this.stopped || !choiceHeard) break;

              const picked = matchChoiceNumber(choiceHeard, choice.heard_value, choice.twin_value);
              if (picked === null) {
                this.silentRetries += 1;
                if (this.silentRetries > this.maxRetries) {
                  await this._end("silence_limit", P.endedSilence);
                  break;
                }
                continue;
              }
              this.silentRetries = 0;
              const updatedDraft = await this.deps.resolveChoice(this.currentDraft, choice.term, picked);
              if (this.stopped) break;
              this.currentDraft = updatedDraft;
              const updatedReadback = updatedDraft.local_readback || updatedDraft.hindi_readback || "";
              if (updatedReadback) {
                await this._speakHalfDuplex(CALL_STATES.SPEAKING_READBACK, updatedReadback);
              }
              break;
            }
            if (this.stopped) break;
          }

          // 5. Ask "send?" and listen for yes / no
          let sendResolved = false;
          while (!this.stopped && !sendResolved) {
            await this._speakHalfDuplex(CALL_STATES.ASKING_SEND, P.askSend);
            if (this.stopped) break;

            const ynHeard = await this._listenRetryLoop(
              CALL_STATES.LISTENING_SEND,
              P.askSend,
              `${P.reprompt} ${P.askSend}`
            );
            if (this.stopped || !ynHeard) break;

            const yn = classifyYesNo(ynHeard);
            if (yn === "yes") {
              sendResolved = true;
              this._setState(CALL_STATES.SENDING, "Sending verified quote...");
              if (typeof this.deps.confirmAndSend === "function") {
                await this.deps.confirmAndSend(this.currentDraft);
              }
              if (this.stopped) break;

              const nextMsg =
                typeof this.deps.nextBuyerMessage === "function"
                  ? await this.deps.nextBuyerMessage()
                  : null;
              if (nextMsg && String(nextMsg).trim()) {
                await this._speakHalfDuplex(CALL_STATES.SENDING, P.sentNext);
                buyerSummary = String(nextMsg).trim();
                this.currentDraft = null;
                advanceToNextBuyer = true;
              } else {
                await this._end("completed", P.sentDone);
                return this.getSnapshot();
              }
            } else if (yn === "no") {
              sendResolved = true;
              await this._speakHalfDuplex(CALL_STATES.SPEAKING_READBACK, P.reaskEdit);
              replyPrompt = P.reaskEdit;
            } else {
              this.silentRetries += 1;
              if (this.silentRetries > this.maxRetries) {
                await this._end("silence_limit", P.endedSilence);
                return this.getSnapshot();
              }
            }
          }
        }
      }

      return this.getSnapshot();
    }
  }

  return {
    CALL_STATES,
    CALL_PROMPTS,
    STOP_WORDS,
    YES_WORDS,
    NO_WORDS,
    isStopCommand,
    classifyYesNo,
    matchChoiceNumber,
    CallFlowMachine,
  };
});
