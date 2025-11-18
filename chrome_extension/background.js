const DOCS_SCOPE = "https://www.googleapis.com/auth/documents";
const DOCS_BASE = "https://docs.googleapis.com/v1/documents";

chrome.action.onClicked.addListener(async (tab) => {
  if (!tab?.id || !tab.url) {
    return;
  }

  if (!tab.url.startsWith("https://docs.google.com/document/")) {
    await annotateTab(tab.id, "Open a Google Doc first.");
    return;
  }

  const docId = extractDocId(tab.url);
  if (!docId) {
    await annotateTab(tab.id, "Unable to determine document ID.");
    return;
  }

  try {
    const token = await getAuthToken();
    const result = await cleanDocument(docId, token);
    const summary = buildSummary(result);
    await annotateTab(tab.id, summary);
  } catch (error) {
    console.error(error);
    const message =
      error?.message ?? "Citation cleaning failed. Check the console.";
    await annotateTab(tab.id, message);
  }
});

function extractDocId(url) {
  const matcher = url.match(/\/document\/d\/([a-zA-Z0-9-_]+)/);
  return matcher ? matcher[1] : null;
}

function getAuthToken() {
  return new Promise((resolve, reject) => {
    chrome.identity.getAuthToken({ interactive: true }, (token) => {
      if (chrome.runtime.lastError || !token) {
        reject(
          new Error(
            chrome.runtime.lastError?.message ??
              "Authorization failed. Ensure OAuth client ID is configured."
          )
        );
        return;
      }
      resolve(token);
    });
  });
}

function buildSummary(result) {
  const parts = [];
  parts.push(`Removed ${result.removedRuns} citation run(s)`);
  if (result.removedWorksCited) {
    parts.push("removed Works Cited section");
  }
  if (result.requestsIssued === 0) {
    parts.length = 0;
    parts.push("Nothing to clean (no superscripts or Works Cited found)");
  }
  return parts.join("; ");
}

async function annotateTab(tabId, message) {
  await chrome.scripting.executeScript({
    target: { tabId },
    func: (text) => {
      const existing = document.getElementById(
        "citation-cleaner-toast-container"
      );
      if (existing) {
        existing.remove();
      }
      const container = document.createElement("div");
      container.id = "citation-cleaner-toast-container";
      container.textContent = text;
      Object.assign(container.style, {
        position: "fixed",
        top: "16px",
        right: "16px",
        maxWidth: "320px",
        padding: "12px 16px",
        background: "#1a73e8",
        color: "#fff",
        fontFamily: "Arial, sans-serif",
        fontSize: "14px",
        borderRadius: "8px",
        zIndex: "999999",
        boxShadow: "0 4px 12px rgba(0,0,0,0.2)",
      });
      document.body.appendChild(container);
      setTimeout(() => container.remove(), 4500);
    },
    args: [message],
  });
}

async function cleanDocument(docId, token) {
  const document = await fetchDocument(docId, token);
  const docEndIndex = getDocumentEndIndex(document);
  const analysis = analyzeDocument(document, docEndIndex);
  if (!analysis.requests.length) {
    return {
      removedRuns: 0,
      removedWorksCited: false,
      requestsIssued: 0,
    };
  }
  await batchUpdate(docId, token, analysis.requests);
  return {
    removedRuns: analysis.citationRuns,
    removedWorksCited: analysis.removedWorksCited,
    requestsIssued: analysis.requests.length,
  };
}

async function fetchDocument(docId, token) {
  const response = await fetch(`${DOCS_BASE}/${docId}`, {
    headers: {
      Authorization: `Bearer ${token}`,
    },
  });
  if (response.status === 401) {
    await invalidateToken(token);
  }
  if (!response.ok) {
    throw new Error(`Docs API fetch failed (${response.status})`);
  }
  return response.json();
}

function invalidateToken(token) {
  return new Promise((resolve) => {
    chrome.identity.removeCachedAuthToken({ token }, resolve);
  });
}

async function batchUpdate(docId, token, requests) {
  const response = await fetch(`${DOCS_BASE}/${docId}:batchUpdate`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${token}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ requests }),
  });
  if (response.status === 401) {
    await invalidateToken(token);
  }
  if (!response.ok) {
    const text = await response.text();
    throw new Error(`Batch update failed (${response.status}): ${text}`);
  }
}

function analyzeDocument(document, docEndIndex) {
  const citationRanges = [];
  let worksCitedRange = null;

  walkStructuralElements(document.body?.content ?? [], (element) => {
    if (element.paragraph) {
      const paragraph = element.paragraph;
      const paragraphText = getParagraphText(paragraph);
      if (paragraphText.trim().toLowerCase() === "works cited") {
        const startIndex = element.startIndex ?? paragraph.startIndex ?? null;
        if (startIndex !== null) {
          worksCitedRange = {
            startIndex,
            endIndex: docEndIndex,
          };
        }
      }
      (paragraph.elements ?? []).forEach((paraElement) => {
        const textRun = paraElement.textRun;
        if (
          !textRun ||
          textRun.textStyle?.baselineOffset !== "SUPERSCRIPT" ||
          paraElement.startIndex === undefined ||
          paraElement.endIndex === undefined
        ) {
          return;
        }
        if (looksLikeCitation(textRun.content)) {
          citationRanges.push({
            startIndex: paraElement.startIndex,
            endIndex: paraElement.endIndex,
          });
        }
      });
    }
  });

  const requests = [];
  citationRanges
    .sort((a, b) => b.startIndex - a.startIndex)
    .forEach((range) => {
      if (range.startIndex < range.endIndex) {
        requests.push({
          deleteContentRange: {
            range: {
              startIndex: range.startIndex,
              endIndex: range.endIndex,
            },
          },
        });
      }
    });

  if (worksCitedRange && worksCitedRange.startIndex < worksCitedRange.endIndex) {
    requests.unshift({
      deleteContentRange: {
        range: worksCitedRange,
      },
    });
  }

  return {
    requests,
    citationRuns: citationRanges.length,
    removedWorksCited: Boolean(worksCitedRange),
  };
}

function getParagraphText(paragraph) {
  return (paragraph.elements ?? [])
    .map((element) => element.textRun?.content ?? "")
    .join("")
    .replace(/\u00a0/g, " ");
}

function looksLikeCitation(text) {
  if (!text) {
    return false;
  }
  const trimmed = text.trim();
  return /^[\[\(]?\d{1,4}(?:[,\-–]\d{1,4})?[\]\)]?$/.test(trimmed);
}

function getDocumentEndIndex(document) {
  const content = document.body?.content ?? [];
  if (!content.length) {
    return 0;
  }
  const last = content[content.length - 1];
  return last.endIndex ?? 0;
}

function walkStructuralElements(elements, visitor) {
  elements.forEach((element) => {
    visitor(element);
    if (element.table) {
      element.table.tableRows?.forEach((row) =>
        row.tableCells?.forEach((cell) =>
          walkStructuralElements(cell.content ?? [], visitor)
        )
      );
    }
    if (element.tableOfContents) {
      walkStructuralElements(element.tableOfContents.content ?? [], visitor);
    }
  });
}

