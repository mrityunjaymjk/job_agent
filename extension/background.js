/**
 * Job Agent AI - Background Service Worker
 * Handles cross-origin Gemini API requests with zero CORS/CSP restrictions.
 */

chrome.runtime.onMessage.addListener((request, sender, sendResponse) => {
  if (request.action === "CALL_GEMINI") {
    (async () => {
      const apiKey = request.apiKey?.trim();
      const model = request.model || "gemini-1.5-flash";
      const prompt = request.prompt;

      if (!apiKey) {
        sendResponse({ success: false, error: "No API key provided" });
        return;
      }

      const endpoint = `https://generativelanguage.googleapis.com/v1beta/models/${model}:generateContent?key=${apiKey}`;

      try {
        const controller = new AbortController();
        const timeoutId = setTimeout(() => controller.abort(), 8000); // 8 second timeout

        const resp = await fetch(endpoint, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            contents: [{ parts: [{ text: prompt }] }],
            generationConfig: { maxOutputTokens: 600, temperature: 0.2 }
          }),
          signal: controller.signal
        });

        clearTimeout(timeoutId);

        if (!resp.ok) {
          const errText = await resp.text();
          sendResponse({ success: false, error: `Gemini API returned ${resp.status}: ${errText}` });
          return;
        }

        const data = await resp.json();
        const text = data.candidates?.[0]?.content?.parts?.[0]?.text?.trim() || "";
        sendResponse({ success: true, text });
      } catch (err) {
        sendResponse({ success: false, error: err.message });
      }
    })();
    return true; // Keep channel open for async response
  }

  if (request.action === "PARSE_RESUME_WITH_GEMINI") {
    (async () => {
      const apiKey = request.apiKey?.trim();
      const model = request.model || "gemini-1.5-flash";
      const mimeType = request.mimeType || "application/pdf";
      const base64Data = request.base64Data || "";

      if (!apiKey || !base64Data) {
        sendResponse({ success: false, error: "Missing API key or resume file data" });
        return;
      }

      const endpoint = `https://generativelanguage.googleapis.com/v1beta/models/${model}:generateContent?key=${apiKey}`;
      const prompt = `Extract all candidate details from the attached resume and return ONLY valid JSON with these exact keys (empty string "" or [] if missing):
{
  "name": "",
  "email": "",
  "phone": "",
  "location": "",
  "linkedin": "",
  "github": "",
  "portfolio": "",
  "years_exp": "",
  "current_company": "",
  "current_title": "",
  "experience_start": "",
  "experience_end": "",
  "previous_company": "",
  "previous_title": "",
  "previous_exp_start": "",
  "previous_exp_end": "",
  "degree": "",
  "major": "",
  "school": "",
  "grad_year": "",
  "undergrad_degree": "",
  "undergrad_major": "",
  "undergrad_school": "",
  "undergrad_grad_year": "",
  "skills": [],
  "resume_raw_text": "Full clean plain-text transcription of the resume"
}`;

      try {
        const controller = new AbortController();
        const timeoutId = setTimeout(() => controller.abort(), 15000);

        const resp = await fetch(endpoint, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            contents: [{
              parts: [
                { text: prompt },
                { inlineData: { mimeType: mimeType, data: base64Data } }
              ]
            }],
            generationConfig: {
              maxOutputTokens: 2048,
              temperature: 0.1,
              responseMimeType: "application/json"
            }
          }),
          signal: controller.signal
        });

        clearTimeout(timeoutId);

        if (!resp.ok) {
          const errText = await resp.text();
          sendResponse({ success: false, error: `Gemini API returned ${resp.status}: ${errText}` });
          return;
        }

        const data = await resp.json();
        const rawText = data.candidates?.[0]?.content?.parts?.[0]?.text?.trim() || "";
        const jsonMatch = rawText.match(/\{[\s\S]*\}/);
        const parsed = jsonMatch ? JSON.parse(jsonMatch[0]) : JSON.parse(rawText);
        sendResponse({ success: true, parsed });
      } catch (err) {
        sendResponse({ success: false, error: err.message });
      }
    })();
    return true;
  }
});
