const assert = require("assert");
const {
  CALL_STATES,
  CallFlowMachine,
  classifyYesNo,
  isStopCommand,
  matchChoiceNumber,
} = require("../static/call_flow.js");

async function runTests() {
  // 1. Word helpers
  assert.strictEqual(isStopCommand("ruko"), true);
  assert.strictEqual(isStopCommand("Stop please"), true);
  assert.strictEqual(isStopCommand("रुको"), true);
  assert.strictEqual(isStopCommand("50 pieces"), false);

  assert.strictEqual(classifyYesNo("haan theek hai"), "yes");
  assert.strictEqual(classifyYesNo("हो बरोबर आहे"), "yes");
  assert.strictEqual(classifyYesNo("nahi"), "no");
  assert.strictEqual(classifyYesNo("नाही"), "no");

  assert.strictEqual(matchChoiceNumber("पचास", 15, 50), 50);
  assert.strictEqual(matchChoiceNumber("fifteen", 15, 50), 15);
  assert.strictEqual(matchChoiceNumber("something unclear", 15, 50), null);

  // 2. Full happy cycle with forced choice + half-duplex verification + next buyer message
  const events = [];
  const sentDrafts = [];
  let listenTurn = 0;
  const buyerQueue = ["Counter offer: ₹3,500 per piece for 100 pieces?"];

  let machine;
  machine = new CallFlowMachine({
    lang: "hi",
    silenceTimeoutMs: 50,
    maxRetries: 2,
    speak: async (text) => {
      assert.strictEqual(machine.micActive, false, "Half-duplex violated: mic was ON during speak");
      events.push({ type: "speak", state: machine.state, text });
    },
    listen: async ({ state }) => {
      assert.strictEqual(machine.ttsActive, false, "Half-duplex violated: TTS was active during listen");
      events.push({ type: "listen", state });
      listenTurn += 1;
      if (listenTurn === 1) return "pachas piece 15 dollar 2 weeks";
      if (listenTurn === 2) return "पचास"; // Forced choice answer -> 50 instead of 15
      if (listenTurn === 3) return "haan"; // Send #1
      if (listenTurn === 4) return "100 pieces 3800 rupees 2 weeks"; // Buyer #2 reply
      if (listenTurn === 5) return "yes"; // Send #2
      return null;
    },
    draftFromTranscript: async (text) => {
      if (text.includes("15 dollar")) {
        return {
          needs_clarification: false,
          english_draft: "50 pieces $15 2 weeks",
          local_readback: "मात्रा 50 पीस है। कीमत 15 डॉलर है।",
          verification: { verified: true },
          confirm_choices: [
            { term: "unit_price", heard_value: 15, twin_value: 50, spoken_question: "कीमत: पंद्रह या पचास?" },
          ],
        };
      }
      return {
        needs_clarification: false,
        english_draft: "100 pieces ₹3800 2 weeks",
        local_readback: "मात्रा 100 पीस है। कीमत 3800 रुपये है।",
        verification: { verified: true },
        confirm_choices: [],
      };
    },
    resolveChoice: async (_draft, term, picked) => {
      assert.strictEqual(term, "unit_price");
      assert.strictEqual(picked, 50);
      return {
        needs_clarification: false,
        english_draft: "50 pieces $50 2 weeks",
        local_readback: "मात्रा 50 पीस है। कीमत 50 डॉलर है।",
        verification: { verified: true },
        confirm_choices: [],
      };
    },
    confirmAndSend: async (draft) => {
      sentDrafts.push(draft.english_draft);
    },
    nextBuyerMessage: async () => buyerQueue.shift() || null,
  });

  const snap = await machine.start("Buyer inquiry #1: 50 silk sarees price?");
  assert.strictEqual(snap.state, CALL_STATES.ENDED);
  assert.strictEqual(snap.stopReason, "completed");
  assert.strictEqual(snap.halfDuplexViolations, 0);
  assert.deepStrictEqual(sentDrafts, ["50 pieces $50 2 weeks", "100 pieces ₹3800 2 weeks"]);
  assert.ok(machine.history.includes(CALL_STATES.SPEAKING_BUYER));
  assert.ok(machine.history.includes(CALL_STATES.LISTENING_REPLY));
  assert.ok(machine.history.includes(CALL_STATES.LISTENING_CHOICE));
  assert.ok(machine.history.includes(CALL_STATES.ASKING_SEND));
  assert.ok(machine.history.includes(CALL_STATES.LISTENING_SEND));
  assert.ok(machine.history.includes(CALL_STATES.SENDING));

  // 3. Re-prompt on silence and end after 2 re-prompts (3 silent turns total)
  let silentCalls = 0;
  let repromptSpeaks = 0;
  const silentMachine = new CallFlowMachine({
    lang: "mr",
    silenceTimeoutMs: 10,
    maxRetries: 2,
    speak: async (_t) => {
      if (silentCalls > 0) repromptSpeaks += 1;
    },
    listen: async () => {
      silentCalls += 1;
      return null;
    },
  });
  const silentSnap = await silentMachine.start("Inquiry in Marathi");
  assert.strictEqual(silentSnap.state, CALL_STATES.ENDED);
  assert.strictEqual(silentSnap.stopReason, "silence_limit");
  assert.strictEqual(silentCalls, 3); // initial listen + 2 re-prompts -> ended
  assert.ok(repromptSpeaks >= 2);
  assert.strictEqual(silentSnap.halfDuplexViolations, 0);

  // 4. "ruko" / "stop" ends call immediately without drafting/sending
  let draftedOnStop = false;
  const stopMachine = new CallFlowMachine({
    lang: "hr",
    speak: async () => {},
    listen: async () => "ruko bhai",
    draftFromTranscript: async () => {
      draftedOnStop = true;
      return {};
    },
  });
  const stopSnap = await stopMachine.start("Inquiry in Haryanvi");
  assert.strictEqual(stopSnap.state, CALL_STATES.ENDED);
  assert.strictEqual(stopSnap.stopReason, "stop_word");
  assert.strictEqual(draftedOnStop, false);

  // 5. "nahi" at send prompt loops cleanly back to reply edit before sending
  let editLoopCount = 0;
  let finalSent = null;
  let editTurns = 0;
  const noThenYes = new CallFlowMachine({
    lang: "gu",
    speak: async () => {},
    listen: async () => {
      editTurns += 1;
      if (editTurns === 1) return "100 pieces 200 rupees";
      if (editTurns === 2) return "ના"; // no -> re-edit
      if (editTurns === 3) return "100 pieces 250 rupees";
      if (editTurns === 4) return "હા"; // yes -> send
      return null;
    },
    draftFromTranscript: async (text) => {
      editLoopCount += 1;
      return {
        needs_clarification: false,
        english_draft: text,
        local_readback: text,
        verification: { verified: true },
        confirm_choices: [],
      };
    },
    confirmAndSend: async (d) => {
      finalSent = d.english_draft;
    },
    nextBuyerMessage: async () => null,
  });
  const editSnap = await noThenYes.start("Inquiry in Gujarati");
  assert.strictEqual(editSnap.stopReason, "completed");
  assert.strictEqual(editLoopCount, 2);
  assert.strictEqual(finalSent, "100 pieces 250 rupees");

  console.log("test_call_flow.js: all hands-free call state machine assertions passed");
}

runTests().catch((err) => {
  console.error(err);
  process.exit(1);
});
