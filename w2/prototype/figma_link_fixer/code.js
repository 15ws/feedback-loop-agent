// Local development plugin for the FeedbackLoop W2 prototype.
// The html.to.design import turned anchors into Figma URL actions pointing at
// its temporary localhost server. This plugin replaces those URL actions with
// native NODE/NAVIGATE prototype interactions between the six imported frames.
// Links from a screen back to itself are removed instead: Figma does not allow
// a frame to navigate to itself, and the browser normally treats those links
// (such as the active sidebar item) as a no-op.
// "Add hyperlinks" in html.to.design also sets text-range hyperlinks on the
// link label itself. Those are separate from prototype reactions: they show a
// 127.0.0.1 tooltip on hover and open the browser even after a node has a
// correct Navigate to interaction. Clear those text hyperlinks here too.
// It does not touch the network or any file outside this Figma document.

const TARGET_FILES = [
  "01_dashboard.html",
  "02_inbox.html",
  "03_detail_APP-003.html",
  "04_groups_G02.html",
  "05_exceptions.html",
  "06_settings.html",
];

figma.showUI(__html__, { width: 560, height: 560, themeColors: true });

function idScore(id) {
  const tail = String(id).split(":").pop();
  return Number(tail) || 0;
}

function reactionNodes(root) {
  const found = [];
  const stack = [root];
  while (stack.length) {
    const node = stack.pop();
    try {
      if (Array.isArray(node.reactions) && node.reactions.length > 0) found.push(node);
    } catch (err) {
      // A few node types do not expose reactions; they simply cannot hold links.
    }
    try {
      if (node.children) for (const child of node.children) stack.push(child);
    } catch (err) {
      // Instances or virtual nodes can reject child traversal.
    }
  }
  return found;
}

function mappedFile(url) {
  const text = String(url || "");
  return TARGET_FILES.find((file) => text.includes(file)) || null;
}

async function clearImportedTextHyperlinks(root, report) {
  const stack = [root];
  while (stack.length) {
    const node = stack.pop();
    try {
      if (node.children) for (const child of node.children) stack.push(child);
    } catch (err) {
      // Some node types expose no children; they cannot carry text anyway.
    }
    if (node.type !== "TEXT") continue;
    try {
      if (!node.characters || !node.characters.length) continue;
      const linkedSegments = node
        .getStyledTextSegments(["hyperlink"])
        .filter((segment) => segment.hyperlink);
      if (!linkedSegments.length) continue;

      // Changing text range styles requires the relevant font(s) to be loaded.
      try {
        if (node.fontName !== figma.mixed) {
          await figma.loadFontAsync(node.fontName);
        } else {
          for (const segment of node.getStyledTextSegments(["fontName"])) {
            await figma.loadFontAsync(segment.fontName);
          }
        }
      } catch (err) {
        report.textHyperlinkErrors.push(
          String(node.name || node.id) + " font: " + String(err)
        );
      }

      for (const segment of linkedSegments) {
        node.setRangeHyperlink(segment.start, segment.end, null);
        report.textHyperlinksRemoved += 1;
      }
      report.textHyperlinkNodesCleared += 1;
    } catch (err) {
      report.textHyperlinkErrors.push(
        String(node.name || node.id) + ": " + String(err)
      );
    }
  }
}

async function main() {
  await figma.loadAllPagesAsync();
  const page = figma.currentPage;
  const top = page.children;
  const roots = top.filter(
    (node) =>
      typeof node.name === "string" &&
      TARGET_FILES.some((file) => node.name.startsWith(file))
  );

  const targets = {};
  const candidates = {};
  for (const file of TARGET_FILES) {
    const matches = roots
      .filter((node) => node.name.startsWith(file))
      .slice()
      .sort((a, b) => idScore(a.id) - idScore(b.id));
    candidates[file] = matches.map((n) => ({ id: n.id, name: n.name, type: n.type }));
    if (matches.length) targets[file] = matches[matches.length - 1];
  }

  const report = {
    plugin: "FeedbackLoop Figma Link Fixer",
    page: page.name,
    topLevelCount: top.length,
    rootCount: roots.length,
    candidates,
    targets: Object.fromEntries(
      Object.entries(targets).map(([file, node]) => [file, { id: node.id, name: node.name }])
    ),
    nodesWithReactions: 0,
    nodesUpdated: 0,
    urlActionsSeen: 0,
    urlActionsReplaced: 0,
    selfUrlActionsRemoved: 0,
    urlActionsUnmapped: 0,
    unmappedSamples: [],
    textHyperlinkNodesCleared: 0,
    textHyperlinksRemoved: 0,
    textHyperlinkErrors: [],
    errors: [],
  };

  const missing = TARGET_FILES.filter((file) => !targets[file]);
  if (missing.length) report.errors.push("missing top-level frames: " + missing.join(", "));

  for (const root of roots) {
    const rootFile = TARGET_FILES.find((file) => root.name.startsWith(file));
    for (const node of reactionNodes(root)) {
      report.nodesWithReactions += 1;
      const original = JSON.parse(JSON.stringify(node.reactions));
      const updated = JSON.parse(JSON.stringify(node.reactions));
      let changed = false;
      for (const reaction of updated) {
        if (!Array.isArray(reaction.actions)) continue;
        for (let i = 0; i < reaction.actions.length; i += 1) {
          const action = reaction.actions[i];
          if (action && action.type === "URL") {
            report.urlActionsSeen += 1;
            const file = mappedFile(action.url);
            if (!file || !targets[file]) {
              report.urlActionsUnmapped += 1;
              if (report.unmappedSamples.length < 8) {
                report.unmappedSamples.push(String(action.url || "").slice(0, 180));
              }
              continue;
            }
            // A nav link to the current screen must be a no-op. "Navigate to"
            // cannot target the frame itself in Figma, so remove that action
            // instead of leaving the dead localhost URL in place.
            if (file === rootFile) {
              reaction.actions[i] = null;
              report.selfUrlActionsRemoved += 1;
              changed = true;
              continue;
            }
            reaction.actions[i] = {
              type: "NODE",
              destinationId: targets[file].id,
              navigation: "NAVIGATE",
              transition: {
                type: "SMART_ANIMATE",
                easing: { type: "EASE_OUT" },
                duration: 0.15,
              },
              preserveScrollPosition: false,
            };
            report.urlActionsReplaced += 1;
            changed = true;
          }
        }
        reaction.actions = reaction.actions.filter(Boolean);
      }
      for (let i = updated.length - 1; i >= 0; i -= 1) {
        if (!Array.isArray(updated[i].actions) || updated[i].actions.length === 0) {
          updated.splice(i, 1);
        }
      }
      if (!changed) continue;
      try {
        await node.setReactionsAsync(updated);
        report.nodesUpdated += 1;
      } catch (err) {
        report.errors.push(String(node.name || node.id) + ": " + String(err));
      }
    }
    await clearImportedTextHyperlinks(root, report);
  }

  console.log("FeedbackLoop Figma Link Fixer report", report);
  figma.notify(
    "原型链接修复完成：" +
      report.urlActionsReplaced +
      " 个 URL 链接 → 页面间跳转" +
      (report.selfUrlActionsRemoved
        ? "，移除 " + report.selfUrlActionsRemoved + " 个指向本页的旧链接"
        : "") +
      (report.errors.length ? "（有错误，请查看面板）" : ""),
    { timeout: 8000 }
  );
  figma.ui.postMessage({ type: "report", report });
}

figma.ui.onmessage = (message) => {
  if (message && message.type === "close") figma.closePlugin();
};

main().catch((err) => {
  const report = { plugin: "FeedbackLoop Figma Link Fixer", fatalError: String(err), stack: String(err && err.stack || "") };
  console.error(err);
  figma.ui.postMessage({ type: "report", report });
});
