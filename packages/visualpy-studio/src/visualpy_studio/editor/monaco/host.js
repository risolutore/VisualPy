// Page side of the bridge: Python calls window.vpy.*, the page reports back through `bridge`.
"use strict";

require.config({ paths: { vs: "vendor/vs" } });

new QWebChannel(qt.webChannelTransport, (channel) => {
  const bridge = channel.objects.bridge;

  require(["vs/editor/editor.main"], () => {
    const LF = monaco.editor.EndOfLinePreference.LF;
    const model = monaco.editor.createModel("", "python");
    const editor = monaco.editor.create(document.getElementById("editor"), {
      model,
      automaticLayout: true,
      fontSize: 14,
      insertSpaces: true,
      tabSize: 4,
      detectIndentation: false,
      rulers: [100],
      scrollBeyondLastLine: false,
      fixedOverflowWidgets: true,
    });

    let epoch = 0; // Raised by every Python-side write, so stale page reports can be ignored
    let controls = [];
    const text = () => model.getValue(LF);

    model.onDidChangeContent(() => bridge.report_text(epoch, text()));

    monaco.languages.registerCompletionItemProvider("python", {
      triggerCharacters: ["."],
      provideCompletionItems(_model, position) {
        const before = model.getLineContent(position.lineNumber).slice(0, position.column - 1);
        const match = /\bself\.(\w*)$/.exec(before);
        if (!match) return { suggestions: [] };
        const range = new monaco.Range(
          position.lineNumber, position.column - match[1].length,
          position.lineNumber, position.column);
        return {
          suggestions: controls.map((name) => ({
            label: name,
            insertText: name,
            kind: monaco.languages.CompletionItemKind.Field,
            range,
          })),
        };
      },
    });

    window.vpy = {
      load(newEpoch, value) {
        epoch = newEpoch;
        model.setValue(value);
        model.setEOL(monaco.editor.EndOfLineSequence.LF);
      },
      // One undoable edit limited to the part that changed, so cursor and history survive
      replace(newEpoch, value) {
        epoch = newEpoch;
        const old = text();
        const max = Math.min(old.length, value.length);
        let start = 0;
        while (start < max && old[start] === value[start]) start++;
        let end = 0;
        while (end < max - start && old[old.length - 1 - end] === value[value.length - 1 - end]) end++;
        editor.pushUndoStop();
        editor.executeEdits("visualpy", [{
          range: monaco.Range.fromPositions(
            model.getPositionAt(start), model.getPositionAt(old.length - end)),
          text: value.slice(start, value.length - end),
          forceMoveMarkers: true,
        }]);
        editor.pushUndoStop();
      },
      goto(line) {
        const n = Math.min(Math.max(1, line), model.getLineCount());
        const content = model.getLineContent(n);
        const start = content.trim() === "pass" ? content.indexOf("pass") + 1 : content.length + 1;
        editor.setSelection(new monaco.Range(n, start, n, content.length + 1));
        editor.revealLineInCenter(n);
        editor.focus();
      },
      setControls(names) { controls = names; },
      setDark(dark) { monaco.editor.setTheme(dark ? "vs-dark" : "vs"); },
      undo() { editor.trigger("visualpy", "undo", null); },
      insert(value) {
        editor.pushUndoStop();
        editor.executeEdits("visualpy", [{ range: editor.getSelection(), text: value }]);
        editor.pushUndoStop();
      },
      snapshot() { return JSON.stringify([epoch, text()]); },
    };
    bridge.page_ready();
  });
});
