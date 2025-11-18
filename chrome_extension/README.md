# Citation Cleaner Chrome Extension

This experimental Chrome extension lets you run the same cleanup workflow directly against Google Docs. Click the toolbar icon while viewing a Doc and it will:

1. Request access via OAuth (Docs scope).
2. Pull the document structure through the Google Docs API.
3. Delete superscript citation runs (e.g., `¹`, `[2]`) detected in the body, tables, headers, and footers.
4. Remove the first `Works Cited` heading and every element that follows.

> ⚠️ The extension does **not** ship with a production OAuth client. You must supply your own Google Cloud OAuth client ID that has the Docs API enabled.

## Setup

1. Create a Google Cloud project with the *Google Docs API* enabled.
2. Configure an OAuth client of type *Chrome App*. Copy the generated client ID and replace `REPLACE_WITH_OAUTH_CLIENT_ID.apps.googleusercontent.com` in `manifest.json`.
3. Load the extension:
   - Open `chrome://extensions`
   - Toggle *Developer mode*
   - Click **Load unpacked** and select the `chrome_extension` directory.

## Usage

1. Open a Google Doc (`https://docs.google.com/document/d/<ID>/edit`).
2. Click the *Citation Cleaner* icon in the Chrome toolbar.
3. Grant OAuth permission when prompted (first run).
4. Watch for the in-page toast confirming how many superscript runs and whether the `Works Cited` section were removed.

## Implementation Notes

- `background.js` runs as an MV3 service worker and handles OAuth, Docs API calls, and in-page toast injection.
- Citation detection mirrors the Python script logic by targeting superscript text runs whose content matches `[\[\(]?\d+[\]\)]?`.
- The entire tail of the document is trimmed once a paragraph whose normalized text equals `works cited` is found.
- Requests are sent via `documents.batchUpdate` in descending index order to avoid shifting offsets while deleting.

Customize or extend detection rules inside `looksLikeCitation()` if your Docs use different citation patterns.

