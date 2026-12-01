/**
 * Job Agent AI - Client-Side Resume Text Extractor & Structured Parser
 * Extracts text from .txt, .docx, and .pdf files in the Chrome Extension popup
 * and populates Personal, Experience, Education, Skills, and Plain-Text fields.
 */
(function (root) {
  "use strict";

  const COMMON_SKILLS = [
    "Python", "JavaScript", "TypeScript", "Java", "C++", "C#", "Go", "Rust", "PHP",
    "Ruby", "Swift", "Kotlin", "Scala", "R", "SQL", "HTML", "CSS", "Bash", "Shell",
    "PowerShell", "Shell Scripting",
    "ServiceNow", "Salesforce", "Active Directory", "Azure Active Directory", "Microsoft Entra ID",
    "Intune", "Incident Management", "Problem Management", "Change Management", "SLA Compliance",
    "Service Desk", "Technical Support", "Helpdesk", "ITIL", "ITSM", "VMware", "Hyper-V",
    "Microsoft 365", "Office 365", "Windows", "Windows Server", "Linux", "Unix", "Ubuntu",
    "CentOS", "RHEL", "DNS", "DHCP", "TCP/IP", "VPN", "Firewall", "Jira", "Confluence",
    "React", "React Native", "Vue.js", "Vue", "Angular", "Next.js", "Nuxt.js",
    "Svelte", "Redux", "Tailwind CSS", "Bootstrap", "Webpack", "Vite", "GraphQL",
    "REST API", "REST APIs", "Node.js", "Express.js", "Django", "Flask", "FastAPI",
    "Spring Boot", "Spring Security", "Hibernate", "JPA", "Ruby on Rails", "ASP.NET", "Laravel",
    "Machine Learning", "Deep Learning", "Artificial Intelligence", "LLM", "NLP",
    "Computer Vision", "TensorFlow", "PyTorch", "Keras", "Scikit-Learn", "Pandas",
    "NumPy", "OpenCV", "Hugging Face", "LangChain", "LlamaIndex", "Generative AI",
    "Prompt Engineering", "Data Engineering", "Apache Spark", "Airflow", "Kafka",
    "Snowflake", "Databricks", "BigQuery", "Tableau", "Power BI",
    "AWS", "Amazon Web Services", "Azure", "Google Cloud", "GCP", "Docker",
    "Kubernetes", "Terraform", "CI/CD", "GitHub Actions", "GitLab CI", "Jenkins",
    "Ansible", "Prometheus", "Grafana", "Nginx", "Microservices",
    "PostgreSQL", "MySQL", "MongoDB", "Redis", "Elasticsearch", "DynamoDB",
    "SQLite", "Cassandra", "Supabase", "Firebase", "Stripe", "Swagger", "Postman",
    "Git", "GitHub", "GitLab", "Agile", "Scrum", "TDD", "Unit Testing",
    "System Design", "OOP", "Software Architecture", "Cybersecurity"
  ];

  const DATE_TOKEN = "(?:(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\\.?\\s+\\d{4}|\\d{1,2}/\\d{4}|\\d{4})";
  const DATE_RANGE_RE = new RegExp(`(${DATE_TOKEN})\\s*(?:-|–|—|to)\\s*(${DATE_TOKEN}|Present|Current|Now)`, "i");
  const DEGREE_LINE_RE = /\b(?:Post\s*Graduate\s*Diploma|PG[\s\-]?DAC|Master(?:\s+of\s+\w+)?|M\.?\s*Tech|M\.?\s*S\.?|MBA|MCA|Bachelor(?:\s+of\s+\w+)?|B\.?\s*Tech|B\.?\s*E\.?|B\.?\s*Sc\.?|B\.?\s*S\.?|BCA|Diploma|Associate(?:\s+of\s+\w+)?|Ph\.?\s*D\.?)\b/i;
  const SCHOOL_LINE_RE = /\b(?:University|Institute|College|School|Academy|IIT|NIT|IIIT|BITS|Polytechnic|MIT)\b/i;

  function cleanEntity(str) {
    let s = String(str || "").replace(/^[\s\-\|,•·]+|[\s\-\|,•·]+$/g, "").trim();
    while (s.startsWith("(") && (s.split("(").length - 1) > (s.split(")").length - 1)) {
      s = s.slice(1).trim();
    }
    while (s.endsWith(")") && (s.split(")").length - 1) > (s.split("(").length - 1)) {
      s = s.slice(0, -1).trim();
    }
    while (s.endsWith("(")) s = s.slice(0, -1).trim();
    while (s.startsWith(")")) s = s.slice(1).trim();
    return s.replace(/^[\s\-\|,•·]+|[\s\-\|,•·]+$/g, "").trim();
  }

  function decodeXmlEntities(str) {
    return String(str || "")
      .replace(/&amp;/g, "&")
      .replace(/&lt;/g, "<")
      .replace(/&gt;/g, ">")
      .replace(/&quot;/g, '"')
      .replace(/&apos;/g, "'")
      .replace(/&#(\d+);/g, (_, n) => String.fromCharCode(parseInt(n, 10)))
      .replace(/&#x([0-9a-fA-F]+);/g, (_, h) => String.fromCharCode(parseInt(h, 16)));
  }

  async function decompressBytes(bytes, format) {
    if (typeof DecompressionStream === "undefined") {
      throw new Error("DecompressionStream not supported");
    }
    const ds = new DecompressionStream(format);
    const stream = new Blob([bytes]).stream().pipeThrough(ds);
    const ab = await new Response(stream).arrayBuffer();
    return new Uint8Array(ab);
  }

  function readUint16LE(bytes, offset) {
    return bytes[offset] | (bytes[offset + 1] << 8);
  }

  function readUint32LE(bytes, offset) {
    return (bytes[offset] | (bytes[offset + 1] << 8) | (bytes[offset + 2] << 16) | (bytes[offset + 3] << 24)) >>> 0;
  }

  async function extractZipEntries(uint8, targetNames) {
    const results = {};
    const wanted = new Set(targetNames.map((n) => n.toLowerCase()));
    const decoder = new TextDecoder("utf-8", { fatal: false });

    // Locate End of Central Directory (PK\x05\x06)
    let eocdOffset = -1;
    const minSearch = Math.max(0, uint8.length - 65557);
    for (let i = uint8.length - 22; i >= minSearch; i--) {
      if (uint8[i] === 0x50 && uint8[i + 1] === 0x4b && uint8[i + 2] === 0x05 && uint8[i + 3] === 0x06) {
        eocdOffset = i;
        break;
      }
    }

    if (eocdOffset !== -1) {
      const cdCount = readUint16LE(uint8, eocdOffset + 10);
      let cdOffset = readUint32LE(uint8, eocdOffset + 16);
      for (let idx = 0; idx < cdCount && cdOffset + 46 <= uint8.length; idx++) {
        if (readUint32LE(uint8, cdOffset) !== 0x02014b50) break;
        const method = readUint16LE(uint8, cdOffset + 10);
        const compSize = readUint32LE(uint8, cdOffset + 20);
        const nameLen = readUint16LE(uint8, cdOffset + 28);
        const extraLen = readUint16LE(uint8, cdOffset + 30);
        const commentLen = readUint16LE(uint8, cdOffset + 32);
        const localHeaderOffset = readUint32LE(uint8, cdOffset + 42);
        const fileName = decoder.decode(uint8.subarray(cdOffset + 46, cdOffset + 46 + nameLen));
        cdOffset += 46 + nameLen + extraLen + commentLen;

        if (!wanted.has(fileName.toLowerCase())) continue;
        if (localHeaderOffset + 30 > uint8.length) continue;
        const lhNameLen = readUint16LE(uint8, localHeaderOffset + 26);
        const lhExtraLen = readUint16LE(uint8, localHeaderOffset + 28);
        const dataStart = localHeaderOffset + 30 + lhNameLen + lhExtraLen;
        const slice = uint8.subarray(dataStart, dataStart + compSize);
        if (method === 0) {
          results[fileName] = decoder.decode(slice);
        } else if (method === 8) {
          try {
            const raw = await decompressBytes(slice, "deflate-raw");
            results[fileName] = decoder.decode(raw);
          } catch (e) {
            // Skip undecodable entry
          }
        }
      }
    }
    return results;
  }

  async function extractTextFromDocxBytes(uint8) {
    const entries = await extractZipEntries(uint8, ["word/document.xml", "word/_rels/document.xml.rels"]);
    const docXml = entries["word/document.xml"] || "";
    const relsXml = entries["word/_rels/document.xml.rels"] || "";
    if (!docXml) return "";

    const lines = [];
    // Walk paragraphs (<w:p ...>...</w:p>)
    const pMatches = docXml.match(/<w:p\b[^>]*>[\s\S]*?<\/w:p>/g) || [];
    for (const pXml of pMatches) {
      let pText = pXml
        .replace(/<w:tab\b[^>]*\/>/g, " | ")
        .replace(/<w:br\b[^>]*\/>/g, "\n");
      const runs = [];
      const tRe = /<w:t\b[^>]*>([\s\S]*?)<\/w:t>/g;
      let m;
      while ((m = tRe.exec(pText)) !== null) {
        runs.push(decodeXmlEntities(m[1]));
      }
      const joined = runs.join("").replace(/\s+/g, " ").trim();
      if (joined) lines.push(joined);
    }

    if (relsXml) {
      const linkRe = /Target="(https?:\/\/[^"]+)"/gi;
      let lm;
      while ((lm = linkRe.exec(relsXml)) !== null) {
        const url = decodeXmlEntities(lm[1]);
        if (/linkedin\.com|github\.com/i.test(url)) {
          lines.push(url);
        }
      }
    }
    return lines.join("\n");
  }

  function decodePdfStringLiteral(raw) {
    let out = "";
    for (let i = 0; i < raw.length; i++) {
      const ch = raw[i];
      if (ch === "\\" && i + 1 < raw.length) {
        const nxt = raw[i + 1];
        if (nxt === "n") { out += "\n"; i++; }
        else if (nxt === "r") { out += "\r"; i++; }
        else if (nxt === "t") { out += "\t"; i++; }
        else if (nxt === "b" || nxt === "f") { i++; }
        else if (nxt === "(" || nxt === ")" || nxt === "\\") { out += nxt; i++; }
        else if (/[0-7]/.test(nxt)) {
          const oct = raw.slice(i + 1, i + 4).match(/^[0-7]{1,3}/)[0];
          out += String.fromCharCode(parseInt(oct, 8));
          i += oct.length;
        } else {
          out += nxt;
          i++;
        }
      } else {
        out += ch;
      }
    }
    return out;
  }

  function decodePdfHexString(hex) {
    const clean = hex.replace(/\s+/g, "");
    if (!clean) return "";
    if (clean.toUpperCase().startsWith("FEFF")) {
      let out = "";
      for (let i = 4; i + 3 < clean.length; i += 4) {
        out += String.fromCharCode(parseInt(clean.slice(i, i + 4), 16));
      }
      return out;
    }
    let out = "";
    for (let i = 0; i + 1 < clean.length; i += 2) {
      const code = parseInt(clean.slice(i, i + 2), 16);
      if (code >= 32 || code === 10 || code === 9) {
        out += String.fromCharCode(code);
      }
    }
    return out;
  }

  function extractTextFromPdfContentStream(contentStr) {
    const lines = [];
    const btRe = /BT([\s\S]*?)ET/g;
    let btMatch;
    while ((btMatch = btRe.exec(contentStr)) !== null) {
      const block = btMatch[1];
      let currentLine = "";
      let i = 0;
      while (i < block.length) {
        const ch = block[i];
        if (ch === "(") {
          let depth = 1;
          let j = i + 1;
          while (j < block.length && depth > 0) {
            if (block[j] === "\\" && j + 1 < block.length) {
              j += 2;
              continue;
            }
            if (block[j] === "(") depth++;
            else if (block[j] === ")") depth--;
            j++;
          }
          const lit = decodePdfStringLiteral(block.slice(i + 1, j - 1));
          currentLine += lit;
          i = j;
        } else if (ch === "<" && block[i + 1] !== "<") {
          const endIdx = block.indexOf(">", i + 1);
          if (endIdx !== -1) {
            currentLine += decodePdfHexString(block.slice(i + 1, endIdx));
            i = endIdx + 1;
          } else {
            i++;
          }
        } else if (ch === "[") {
          // TJ array: strings + kerning offsets
          let j = i + 1;
          while (j < block.length && block[j] !== "]") {
            if (block[j] === "(") {
              let depth = 1;
              let k = j + 1;
              while (k < block.length && depth > 0) {
                if (block[k] === "\\" && k + 1 < block.length) { k += 2; continue; }
                if (block[k] === "(") depth++;
                else if (block[k] === ")") depth--;
                k++;
              }
              currentLine += decodePdfStringLiteral(block.slice(j + 1, k - 1));
              j = k;
            } else if (block[j] === "<" && block[j + 1] !== "<") {
              const endIdx = block.indexOf(">", j + 1);
              if (endIdx !== -1) {
                currentLine += decodePdfHexString(block.slice(j + 1, endIdx));
                j = endIdx + 1;
              } else {
                j++;
              }
            } else if (block[j] === "-" || /\d/.test(block[j])) {
              const numMatch = block.slice(j).match(/^-?\d+(?:\.\d+)?/);
              if (numMatch) {
                const kern = parseFloat(numMatch[0]);
                if (kern < -120 && currentLine && !currentLine.endsWith(" ")) {
                  currentLine += " ";
                }
                j += numMatch[0].length;
              } else {
                j++;
              }
            } else {
              j++;
            }
          }
          i = j + 1;
        } else if (/[A-Za-z'"]/.test(ch)) {
          const opMatch = block.slice(i).match(/^(Td|TD|T\*|Tm|'|")\b|^(T\*|'|")/);
          if (opMatch) {
            const op = opMatch[0];
            if (op === "Td" || op === "TD" || op === "T*" || op === "Tm" || op === "'" || op === '"') {
              if (currentLine.trim()) {
                lines.push(currentLine.trim());
                currentLine = "";
              }
            }
            i += op.length;
          } else {
            i++;
          }
        } else {
          i++;
        }
      }
      if (currentLine.trim()) {
        lines.push(currentLine.trim());
      }
    }
    return lines.join("\n");
  }

  async function extractTextFromPdfBytes(uint8) {
    let rawLatin = "";
    const chunk = 0x8000;
    for (let i = 0; i < uint8.length; i += chunk) {
      rawLatin += String.fromCharCode.apply(null, uint8.subarray(i, Math.min(i + chunk, uint8.length)));
    }

    const extractedParts = [];
    const streamRe = /<<([\s\S]{0,600}?)>>\s*stream\r?\n/g;
    let match;
    while ((match = streamRe.exec(rawLatin)) !== null) {
      const dict = match[1];
      const dataStart = match.index + match[0].length;
      const endStreamIdx = rawLatin.indexOf("endstream", dataStart);
      if (endStreamIdx === -1) break;

      let endIdx = endStreamIdx;
      while (endIdx > dataStart && (rawLatin[endIdx - 1] === "\n" || rawLatin[endIdx - 1] === "\r")) {
        endIdx--;
      }

      const slice = uint8.subarray(dataStart, endIdx);
      let decodedStr = "";
      if (/\/FlateDecode/i.test(dict)) {
        try {
          const dec = await decompressBytes(slice, "deflate");
          decodedStr = new TextDecoder("latin1").decode(dec);
        } catch (e) {
          try {
            const decRaw = await decompressBytes(slice, "deflate-raw");
            decodedStr = new TextDecoder("latin1").decode(decRaw);
          } catch (e2) {
            decodedStr = "";
          }
        }
      } else if (!/\/Filter/i.test(dict)) {
        decodedStr = rawLatin.slice(dataStart, endIdx);
      }

      if (decodedStr && /BT[\s\S]*?ET/.test(decodedStr)) {
        const txt = extractTextFromPdfContentStream(decodedStr);
        if (txt.trim()) extractedParts.push(txt);
      }
    }

    // Also pull embedded /URI(...) annotations (LinkedIn/GitHub/Portfolio)
    const uriRe = /\/URI\s*\(([^)]+)\)/g;
    let um;
    while ((um = uriRe.exec(rawLatin)) !== null) {
      const uri = decodePdfStringLiteral(um[1]).trim();
      if (/^https?:\/\//i.test(uri)) {
        extractedParts.push(uri);
      }
    }

    return extractedParts.join("\n").trim();
  }

  function base64ToUint8Array(base64) {
    const bin = atob(base64);
    const arr = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) {
      arr[i] = bin.charCodeAt(i);
    }
    return arr;
  }

  async function extractTextFromResumeFile(file, base64Data) {
    const name = (file?.name || "").toLowerCase();
    const mime = (file?.type || "").toLowerCase();

    if (name.endsWith(".txt") || mime === "text/plain") {
      if (typeof file?.text === "function") {
        return await file.text();
      }
      return new TextDecoder("utf-8").decode(base64ToUint8Array(base64Data));
    }

    const bytes = typeof file?.arrayBuffer === "function"
      ? new Uint8Array(await file.arrayBuffer())
      : base64ToUint8Array(base64Data);

    if (name.endsWith(".docx") || mime.includes("wordprocessingml")) {
      return await extractTextFromDocxBytes(bytes);
    }

    if (name.endsWith(".pdf") || mime === "application/pdf") {
      return await extractTextFromPdfBytes(bytes);
    }

    return "";
  }

  function extractEmail(text) {
    const m = String(text || "").match(/[\w.\-]+@[\w.\-]+\.\w+/);
    return m ? m[0] : "";
  }

  function extractPhone(text) {
    const m = String(text || "").match(/(\+?\d{1,3}[-.\s]?)?(\(?\d{3}\)?[-.\s]?)?\d{3}[-.\s]?\d{4}/);
    return m ? m[0].trim() : "";
  }

  function extractLocation(text) {
    const lines = String(text || "").split("\n").map((l) => l.trim()).filter(Boolean).slice(0, 12);
    const countries = "India|USA|United States|UK|United Kingdom|Canada|Germany|Australia|Singapore|France|Netherlands|Ireland|UAE|Dubai|Japan|Poland|Spain|Remote";
    const cities = "Pune|Mumbai|Bangalore|Bengaluru|Delhi|New Delhi|Hyderabad|Chennai|Kolkata|Noida|Gurgaon|Gurugram|Ahmedabad|Aundh|San Francisco|New York|Seattle|Austin|London|Berlin|Toronto|Vancouver";

    const re1 = new RegExp(`([A-Za-z\\s]+,\\s*(?:${countries})\\b(?:\\s*\\d{5,6})?)`, "i");
    const re2 = /([A-Za-z\s]+,\s*[A-Z]{2}\b(?:\s*\d{5})?)/;
    const re3 = new RegExp(`(\\b(?:${cities})\\b(?:,\\s*[A-Za-z\\s]+)?)`, "i");
    const re4 = new RegExp(`^(?:${countries})$`, "i");

    for (const line of lines) {
      const parts = line.split(/\||•|·|\t/);
      for (const part of parts) {
        const p = part.trim();
        if (!p || p.includes("@") || /\b\d{7,}\b/.test(p)) continue;
        const m1 = p.match(re1);
        if (m1) return m1[1].trim();
        const m2 = p.match(re2);
        if (m2 && m2[1].split(/\s+/).length <= 6) return m2[1].trim();
        const m3 = p.match(re3);
        if (m3 && m3[1].split(/\s+/).length <= 4) return m3[1].trim();
        const m4 = p.match(re4);
        if (m4) return m4[0].trim();
      }
    }
    return "";
  }

  function inferCountryAndState(location) {
    const loc = String(location || "").trim();
    if (!loc) return { country: "", state: "" };
    const low = loc.toLowerCase();
    if (["india", "pune", "mumbai", "bangalore", "bengaluru", "delhi", "hyderabad", "chennai", "kolkata", "noida", "gurgaon", "gurugram", "ahmedabad", "maharashtra"].some((k) => low.includes(k))) {
      const state = ["pune", "mumbai", "maharashtra", "nagpur", "nashik"].some((k) => low.includes(k)) ? "Maharashtra" : "";
      return { country: "India", state };
    }
    if (["united states", "usa", "u.s.", "san francisco", "new york", "seattle", "austin", "boston", "chicago", "los angeles"].some((k) => low.includes(k)) || /,\s*(?:CA|NY|TX|WA|MA|IL|FL|GA|NC|NJ|VA|CO)\b/.test(loc)) {
      return { country: "United States", state: "" };
    }
    if (["united kingdom", "uk", "london", "manchester", "england", "scotland"].some((k) => low.includes(k))) {
      return { country: "United Kingdom", state: "" };
    }
    if (["canada", "toronto", "vancouver", "montreal"].some((k) => low.includes(k))) {
      return { country: "Canada", state: "" };
    }
    if (["germany", "berlin", "munich", "frankfurt"].some((k) => low.includes(k))) {
      return { country: "Germany", state: "" };
    }
    if (low.includes("singapore")) return { country: "Singapore", state: "" };
    if (["australia", "sydney", "melbourne"].some((k) => low.includes(k))) return { country: "Australia", state: "" };
    return { country: "", state: "" };
  }

  function extractLinks(text) {
    const links = { linkedin: "", github: "", portfolio: "" };
    const li = String(text || "").match(/(?:https?:\/\/)?(?:www\.)?linkedin\.com\/in\/([A-Za-z0-9_-]+)/i);
    if (li && !["in", "jobs", "feed", "posts"].includes(li[1].toLowerCase())) {
      links.linkedin = `https://linkedin.com/in/${li[1]}`;
    }
    const gh = String(text || "").match(/(?:https?:\/\/)?(?:www\.)?github\.com\/([A-Za-z0-9_-]+)/i);
    if (gh && !["join", "login", "features", "explore", "about", "pricing", "topics"].includes(gh[1].toLowerCase())) {
      links.github = `https://github.com/${gh[1]}`;
    }
    const pf = String(text || "").match(/https?:\/\/(?:www\.)?[A-Za-z0-9\-]+\.(?:com|dev|io|me|org|tech|app|in)(?:\/[A-Za-z0-9_\/\-]*)?/gi) || [];
    for (const url of pf) {
      if (!/linkedin\.com|github\.com/i.test(url)) {
        links.portfolio = url;
        break;
      }
    }
    return links;
  }

  function extractSections(text) {
    const secLines = { summary: [], experience: [], education: [], projects: [], skills_raw: [] };
    let currentSec = null;

    for (const line of String(text || "").split("\n")) {
      const clean = line.trim().toLowerCase();
      if (!clean) continue;

      if (/^(summary|professional summary|executive summary|about me|profile|overview)\b/.test(clean)) {
        currentSec = "summary"; continue;
      } else if (/^(experience|work experience|employment history|work history|professional experience|career history)\b/.test(clean)) {
        currentSec = "experience"; continue;
      } else if (/^(education|academic background|academics|qualifications|educational background)\b/.test(clean)) {
        currentSec = "education"; continue;
      } else if (/^(projects|personal projects|technical projects|key projects|academic projects)\b/.test(clean)) {
        currentSec = "projects"; continue;
      } else if (/^(skills|technical skills|core competencies|key skills|technologies|tools & technologies|tools|competencies|areas of expertise)\b/.test(clean)) {
        currentSec = "skills_raw"; continue;
      } else if (/^(languages|certifications|certificates|awards|honors|publications|hobbies|interests|hobbies & interests|activities|extracurricular|volunteer|references)\b/.test(clean)) {
        currentSec = null; continue;
      }

      if (currentSec && secLines[currentSec]) {
        secLines[currentSec].push(line);
      }
    }

    return {
      summary: secLines.summary.slice(0, 20).join("\n").trim(),
      experience: secLines.experience.slice(0, 60).join("\n").trim(),
      education: secLines.education.slice(0, 25).join("\n").trim(),
      projects: secLines.projects.slice(0, 40).join("\n").trim(),
      skills_raw: secLines.skills_raw.slice(0, 40).join("\n").trim()
    };
  }

  function extractSkills(text, skillsRaw) {
    const lowerMap = new Map();

    if (skillsRaw) {
      for (const line of skillsRaw.split("\n")) {
        const afterColon = line.includes(":") ? line.split(":").slice(1).join(":") : line;
        const tokens = afterColon.split(/\||•|·|\u2022|\t|;|,/);
        for (const t of tokens) {
          const cleaned = t
            .replace(/^[\s\u2022\*\-•·>#:\.,;\|\d\)]+/, "")
            .replace(/[\s\.,;\|]+$/, "")
            .trim();
          if (!cleaned || cleaned.length < 2 || cleaned.length > 45 || cleaned.split(/\s+/).length > 5) continue;
          if (["skills", "technical skills", "competencies", "tools", "technologies"].includes(cleaned.toLowerCase())) continue;
          if (!lowerMap.has(cleaned.toLowerCase())) {
            lowerMap.set(cleaned.toLowerCase(), cleaned);
          }
        }
      }
    }

    for (const skill of COMMON_SKILLS) {
      const escaped = skill.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
      const re = new RegExp(`\\b${escaped}\\b`, "i");
      if (re.test(text || "") && !lowerMap.has(skill.toLowerCase())) {
        lowerMap.set(skill.toLowerCase(), skill);
      }
    }

    return Array.from(lowerMap.values()).sort((a, b) => a.toLowerCase().localeCompare(b.toLowerCase()));
  }

  function parseExperienceEntries(expText) {
    if (!expText) return [];
    const lines = expText.split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
    const entries = [];
    for (let i = 0; i < lines.length; i++) {
      const line = lines[i];
      if (/^[•\-\*▪◦–]/.test(line)) continue;

      let mDate = line.match(DATE_RANGE_RE);
      let headerText = line;
      if (!mDate && i + 1 < lines.length && !/^[•\-\*]/.test(lines[i + 1])) {
        const nextM = lines[i + 1].match(DATE_RANGE_RE);
        if (nextM) {
          headerText = `${line} | ${lines[i + 1]}`;
          mDate = headerText.match(DATE_RANGE_RE);
          i++;
        }
      }
      if (!mDate) continue;

      const startDt = mDate[1].trim();
      let endDt = mDate[2].trim();
      if (/^(present|current|now)$/i.test(endDt)) endDt = "Present";

      const beforeDate = headerText.slice(0, mDate.index).replace(/\s*\(\s*$/, "").trim();
      const afterDate = headerText.slice(mDate.index + mDate[0].length).replace(/^\s*\)\s*/, "").trim();
      const combinedLeft = cleanEntity(`${beforeDate} ${afterDate}`.trim());

      let title = "";
      let company = "";

      if (combinedLeft.includes("|")) {
        const parts = combinedLeft.split("|").map(cleanEntity).filter(Boolean);
        if (parts.length >= 2) {
          title = parts[0];
          company = parts[1];
        } else if (parts.length === 1) {
          title = parts[0];
        }
      } else if (combinedLeft.toLowerCase().includes(" at ")) {
        const idx = combinedLeft.toLowerCase().indexOf(" at ");
        title = cleanEntity(combinedLeft.slice(0, idx));
        company = cleanEntity(combinedLeft.slice(idx + 4));
      } else if (/\s+[—\-–]\s+/.test(combinedLeft)) {
        const mSep = combinedLeft.match(/\s+[—\-–]\s+/);
        title = cleanEntity(combinedLeft.slice(0, mSep.index));
        company = cleanEntity(combinedLeft.slice(mSep.index + mSep[0].length));
      } else if ((beforeDate.split("(").length - 1) > (beforeDate.split(")").length - 1)) {
        const pIdx = beforeDate.lastIndexOf("(");
        title = cleanEntity(beforeDate.slice(0, pIdx));
        company = cleanEntity(beforeDate.slice(pIdx + 1));
      } else if (combinedLeft.includes(",")) {
        const idx = combinedLeft.indexOf(",");
        title = cleanEntity(combinedLeft.slice(0, idx));
        company = cleanEntity(combinedLeft.slice(idx + 1));
      } else {
        title = combinedLeft;
      }

      company = company.replace(/\s*\((?:Remote|Hybrid|On-?site)\)\s*$/i, "").trim();
      if (title || company) {
        entries.push({ title, company, start: startDt, end: endDt });
      }
    }
    return entries;
  }

  function extractMajorFromDegree(degreeStr) {
    if (!degreeStr) return "";
    const mIn = degreeStr.match(/\bin\s+([A-Za-z0-9 &\/,]+?)(?:\s*\(|$)/i);
    if (mIn) return mIn[1].trim();
    const mDash = degreeStr.match(/(?:B\.?\s*Tech|B\.?\s*E\.?|M\.?\s*Tech|B\.?\s*Sc|M\.?\s*S)\s*[-–:]\s*([A-Za-z0-9 &\/,]+?)(?:\s*\(|$)/i);
    if (mDash) return mDash[1].trim();
    if (/advanced computing|pg[\s\-]?dac/i.test(degreeStr)) return "Advanced Computing / Computer Science";
    return "";
  }

  function parseEducationEntries(eduText) {
    if (!eduText) return [];
    const lines = eduText.split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
    const entries = [];
    for (let i = 0; i < lines.length; i++) {
      const line = lines[i];
      const low = line.toLowerCase();
      if (["achievements", "certifications", "hackerrank", "awards"].some((s) => low.includes(s))) continue;
      if (!DEGREE_LINE_RE.test(line)) continue;

      const mRange = line.match(DATE_RANGE_RE);
      const mYear = line.match(/\b(19\d{2}|20\d{2})\b/);
      let eduStart = mRange ? mRange[1].trim() : "";
      let eduEnd = mRange ? mRange[2].trim() : "";
      let gradYear = "";
      if (eduEnd) {
        const ym = eduEnd.match(/(\d{4})/);
        if (ym) gradYear = ym[1];
      } else if (mYear) {
        gradYear = mYear[1];
      }

      let degClean = line;
      if (mRange) {
        degClean = `${line.slice(0, mRange.index)} ${line.slice(mRange.index + mRange[0].length)}`.trim();
      } else if (mYear) {
        degClean = degClean.replace(new RegExp(`\\(?\\b${mYear[1]}\\b\\)?`), "").trim();
      }

      let school = "";
      if (degClean.includes("|")) {
        const parts = degClean.split("|").map(cleanEntity).filter(Boolean);
        degClean = parts[0] || "";
        if (parts.length > 1) school = parts[1];
      } else if (/\s+[—\-–]\s+/.test(degClean)) {
        const mSep = degClean.match(/\s+[—\-–]\s+/);
        const left = cleanEntity(degClean.slice(0, mSep.index));
        const right = cleanEntity(degClean.slice(mSep.index + mSep[0].length));
        if (SCHOOL_LINE_RE.test(right)) {
          degClean = left;
          school = right;
        }
      }
      degClean = cleanEntity(degClean.replace(/\(\s*\)/g, ""));

      if (i + 1 < lines.length) {
        const nxt = lines[i + 1];
        const nxtLow = nxt.toLowerCase();
        if (!DEGREE_LINE_RE.test(nxt) && !["achievements", "certifications", "hackerrank"].some((s) => nxtLow.includes(s))) {
          if (SCHOOL_LINE_RE.test(nxt) || nxt.includes("|") || DATE_RANGE_RE.test(nxt)) {
            const nxtRange = nxt.match(DATE_RANGE_RE);
            let nxtClean = nxt;
            if (nxtRange && !eduEnd) {
              eduStart = nxtRange[1].trim();
              eduEnd = nxtRange[2].trim();
              const ym = eduEnd.match(/(\d{4})/);
              if (ym) gradYear = ym[1];
              nxtClean = `${nxt.slice(0, nxtRange.index)} ${nxt.slice(nxtRange.index + nxtRange[0].length)}`.trim();
            } else {
              const nxtYr = nxt.match(/\b(19\d{2}|20\d{2})\b/);
              if (nxtYr && !gradYear) {
                gradYear = nxtYr[1];
                nxtClean = nxt.replace(new RegExp(`\\(?\\b${gradYear}\\b\\)?`), "").trim();
              }
            }
            nxtClean = cleanEntity(nxtClean);
            if (nxtClean && !school) school = nxtClean;
            i++;
          }
        }
      }

      const major = extractMajorFromDegree(degClean);
      const university = school.toLowerCase().includes("university") ? school : "";
      entries.push({
        degree: degClean,
        major,
        school,
        university,
        grad_year: gradYear,
        start: eduStart,
        end: eduEnd
      });
    }
    return entries;
  }

  function parseResumeText(rawText) {
    const cleanRaw = String(rawText || "").trim();
    if (!cleanRaw) return null;

    const lines = cleanRaw.split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
    let guessedName = "";
    for (const l of lines.slice(0, 6)) {
      const low = l.toLowerCase();
      if (["resume", "curriculum vitae", "cv", "portfolio", "profile", "contact", "summary"].some((h) => low.includes(h))) continue;
      if (l.includes("@") || /\b\d{6,}\b/.test(l)) continue;
      if (l.split(/\s+/).length <= 5 && !/[|:/\\@]/.test(l)) {
        guessedName = l === l.toUpperCase()
          ? l.toLowerCase().replace(/\b\w/g, (c) => c.toUpperCase())
          : l;
        break;
      }
    }

    const nameParts = guessedName ? guessedName.split(/\s+/) : [];
    const firstName = nameParts[0] || "";
    const lastName = nameParts.length > 1 ? nameParts.slice(1).join(" ") : "";

    const email = extractEmail(cleanRaw);
    const phone = extractPhone(cleanRaw);
    const location = extractLocation(cleanRaw);
    const city = location ? location.split(",")[0].trim() : "";
    const { country, state } = inferCountryAndState(location);
    const finalCountry = country || (phone.startsWith("+91") ? "India" : "");
    const links = extractLinks(cleanRaw);
    const sections = extractSections(cleanRaw);
    const skills = extractSkills(cleanRaw, sections.skills_raw);

    const expEntries = parseExperienceEntries(sections.experience || cleanRaw);
    const eduEntries = parseEducationEntries(sections.education || cleanRaw);
    const currExp = expEntries[0] || {};
    const prevExp = expEntries[1] || {};
    const topEdu = eduEntries[0] || {};
    const secondEdu = eduEntries[1] || {};

    const ym = cleanRaw.match(/(\d+\+?\s*(?:years?|yrs?))\s+(?:of\s+)?(?:[\w\-]+\s+){0,2}experience/i);
    const yearsExp = ym ? ym[1].trim() : "";

    return {
      name: guessedName,
      first_name: firstName,
      last_name: lastName,
      email,
      phone,
      location,
      city,
      state,
      country: finalCountry,
      linkedin: links.linkedin,
      github: links.github,
      portfolio: links.portfolio || links.github,
      skills,
      summary: sections.summary,
      experience: sections.experience || sections.summary,
      education: sections.education,
      current_company: currExp.company || "",
      current_title: currExp.title || "",
      experience_start: currExp.start || "",
      experience_end: currExp.end || "",
      previous_company: prevExp.company || "",
      previous_title: prevExp.title || "",
      previous_exp_start: prevExp.start || "",
      previous_exp_end: prevExp.end || "",
      degree: topEdu.degree || "",
      major: topEdu.major || "",
      school: topEdu.school || "",
      university: topEdu.university || "",
      grad_year: topEdu.grad_year || "",
      education_start: topEdu.start || "",
      education_end: topEdu.end || "",
      undergrad_degree: secondEdu.degree || "",
      undergrad_major: secondEdu.major || "",
      undergrad_school: secondEdu.school || "",
      undergrad_university: secondEdu.university || "",
      undergrad_grad_year: secondEdu.grad_year || "",
      undergrad_start: secondEdu.start || "",
      undergrad_end: secondEdu.end || "",
      years_exp: yearsExp,
      resume_raw_text: cleanRaw
    };
  }

  function mergeResumeIntoProfile(baseProfile, parsed, fileMeta) {
    const next = { ...(baseProfile || {}) };
    if (fileMeta) {
      if (fileMeta.filename) next.resume_filename = fileMeta.filename;
      if (fileMeta.mime) next.resume_mime = fileMeta.mime;
      if (typeof fileMeta.base64 === "string") next.resume_base64 = fileMeta.base64;
    }
    if (!parsed) return next;

    // Personal fields (overwrite when extracted from the resume)
    if (parsed.name) {
      next.name = parsed.name;
      next.first_name = parsed.first_name;
      next.last_name = parsed.last_name;
    }
    if (parsed.email) next.email = parsed.email;
    if (parsed.phone) next.phone = parsed.phone;
    if (parsed.location) {
      next.location = parsed.location;
      next.city = parsed.city;
    }
    if (parsed.state) next.state = parsed.state;
    if (parsed.country) next.country = parsed.country;
    if (parsed.linkedin) next.linkedin = parsed.linkedin;
    if (parsed.github) next.github = parsed.github;
    if (parsed.portfolio) next.portfolio = parsed.portfolio;
    if (parsed.years_exp) next.years_exp = parsed.years_exp;
    if (Array.isArray(parsed.skills) && parsed.skills.length) next.skills = parsed.skills;

    // Resume-derived structured fields below the resume upload (replace cleanly so no stale old-resume data remains)
    const resumeOwnedKeys = [
      "current_company", "current_title", "experience_start", "experience_end",
      "previous_company", "previous_title", "previous_exp_start", "previous_exp_end",
      "degree", "major", "school", "university", "grad_year", "education_start", "education_end",
      "undergrad_degree", "undergrad_major", "undergrad_school", "undergrad_university",
      "undergrad_grad_year", "undergrad_start", "undergrad_end",
      "experience", "education", "resume_raw_text"
    ];
    for (const k of resumeOwnedKeys) {
      if (typeof parsed[k] === "string") {
        next[k] = parsed[k];
      }
    }

    return next;
  }

  const api = {
    extractTextFromResumeFile,
    extractTextFromDocxBytes,
    extractTextFromPdfBytes,
    parseResumeText,
    mergeResumeIntoProfile
  };

  if (typeof module !== "undefined" && module.exports) {
    module.exports = api;
  } else {
    root.JobAgentResumeParser = api;
  }
})(typeof window !== "undefined" ? window : globalThis);
