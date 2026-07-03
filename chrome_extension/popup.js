const SERVER = "http://localhost:5055";
let scrapedData = null;

function setStatus(msg, type = "info") {
  const el = document.getElementById("status");
  el.textContent = msg;
  el.className = type;
}

function fill(id, text) {
  const el = document.getElementById(id);
  if (!el) return;
  if (text && text.trim()) {
    el.textContent = text.trim();
    el.classList.remove("empty");
  } else {
    el.textContent = "(not found)";
    el.classList.add("empty");
  }
}

// Runs INSIDE the LinkedIn tab — must be fully self-contained (no outer scope refs)
function scrapeLinkedInPage() {

  // ── Name from page title (server-rendered, always works) ──────────────────
  let name = "", headlineFromTitle = "";
  const titleRaw = document.title.replace(/\s*\|\s*LinkedIn\s*$/i, "").trim();
  const dashIdx = titleRaw.indexOf(" - ");
  if (dashIdx > 0) {
    name = titleRaw.slice(0, dashIdx).trim();
    headlineFromTitle = titleRaw.slice(dashIdx + 3).trim();
  } else {
    name = titleRaw.trim();
  }

  // ── Parse body.innerText — works regardless of HTML structure ─────────────
  // Split into non-empty lines, trim each
  const lines = (document.body.innerText || "")
    .split("\n")
    .map(l => l.trim())
    .filter(l => l.length > 0);

  const SECTIONS = ["About", "Experience", "Education", "Skills",
                    "Activity", "Licenses & certifications", "Projects",
                    "Recommendations", "Courses", "Honors & awards"];

  // Return lines belonging to a named section (stops at next section heading)
  function getSection(heading) {
    const idx = lines.findIndex(l => l === heading);
    if (idx === -1) return [];
    const out = [];
    for (let i = idx + 1; i < lines.length && out.length < 50; i++) {
      if (SECTIONS.includes(lines[i])) break;
      out.push(lines[i]);
    }
    return out;
  }

  // ── Headline ──────────────────────────────────────────────────────────────
  let headline = headlineFromTitle;
  if (!headline) {
    const ni = lines.findIndex(l => l === name);
    if (ni !== -1) {
      const SKIP_INTRO = /^(more|message|follow|connect|pending|\·|skip to|home|my network|jobs|messaging|notifications|for business|claim)/i;
      for (let i = ni + 1; i < Math.min(ni + 8, lines.length); i++) {
        const l = lines[i];
        if (l.length > 5 && !l.match(/^\d/) && !SECTIONS.includes(l) &&
            !SKIP_INTRO.test(l) && !l.toLowerCase().includes("connection") &&
            !l.toLowerCase().includes("follower")) {
          headline = l; break;
        }
      }
    }
  }

  // ── Current Role — first segment of headline before " | " ─────────────────
  // e.g. "C.E.O | Multi-Award..." → "C.E.O"
  let currentRole = headline ? headline.split(/\s*\|\s*/)[0].trim() : "";
  // If the first segment is very long it IS the whole headline, not a role title
  if (currentRole.length > 60) currentRole = "";

  // ── Location ──────────────────────────────────────────────────────────────
  const geoKw = /dubai|abu dhabi|sharjah|uae|united arab emirates|new zealand|auckland|wellington|christchurch|canada|ontario|toronto|vancouver|calgary|montreal|ottawa|riyadh|doha|kuwait|london|singapore|sydney|melbourne/i;
  const location = lines.slice(0, 40).find(l => geoKw.test(l) && l.length < 80) || "";

  // ── Company — from the intro card (appears between location and About) ──────
  let company = "";
  const introEnd = lines.findIndex(l => l === "About");
  const introLines = lines.slice(0, introEnd > 0 ? introEnd : 50);
  const INTRO_NOISE = /^(more|message|follow|connect|pending|skip|home|my network|jobs|messaging|notifications|for business|claim|contact info|·|connections|followers|500\+|\d)/i;
  const orgCandidates = introLines.filter(l =>
    l.length >= 3 && l.length <= 80 &&
    !INTRO_NOISE.test(l) &&
    l !== name && l !== headline && l !== location &&
    !l.includes("·") &&
    !l.toLowerCase().includes("mutual") &&
    !l.toLowerCase().includes("connection") &&
    !l.match(/\band\b.*\d/i) &&       // "Mohammed, Catherine and 1 other"
    !l.match(/^\d+\s*(followers|connections)/i) &&
    !SECTIONS.includes(l)
  );
  // Take first candidate — company appears before education/mutual lines
  company = orgCandidates[0] || "";

  // ── Skills (Top skills card) ──────────────────────────────────────────────
  const skillsIdx = lines.findIndex(l => l === "Top skills");
  const skills = skillsIdx !== -1 ? (lines[skillsIdx + 1] || "") : "";

  // ── About ─────────────────────────────────────────────────────────────────
  const aboutLines = getSection("About");
  const about = aboutLines.filter(l => l.length > 20 && !l.startsWith("…")).join(" ").slice(0, 800);

  // ── Experience — full career history from the Experience section ───────────
  const expLines = getSection("Experience");
  const careerLines = [];
  const skipLine = /^(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec|\d{4}|present|full.time|part.time|contract|freelance|\d+\s*(yr|mo|year|month)|·$)/i;
  const isLocation = /\b(uae|united arab emirates|dubai|abu dhabi|new zealand|auckland|canada|toronto|vancouver|london|remote)\b/i;

  let ei = 0;
  while (ei < expLines.length && careerLines.length < 6) {
    const role = expLines[ei];
    if (skipLine.test(role) || isLocation.test(role) || role.length < 2 || role === "·") { ei++; continue; }
    let comp = "";
    for (let j = ei + 1; j < Math.min(ei + 6, expLines.length); j++) {
      const next = expLines[j];
      if (!skipLine.test(next) && !isLocation.test(next) && next.length > 1 && next !== "·") {
        comp = next; ei = j; break;
      }
    }
    careerLines.push(comp ? `${role} @ ${comp}` : role);
    ei++;
  }

  // ── Recent Activity ───────────────────────────────────────────────────────
  const actLines = getSection("Activity");
  // Filter out: the person's own headline (appears in every post preview), digit lines, short lines
  const recentActivity = actLines
    .filter(l => l.length > 20 && !l.match(/^\d/) && l !== headline && l !== name)
    .slice(0, 2).join(" | ")
    || "No recent activity visible";

  // ── Followers count ───────────────────────────────────────────────────────
  const followerLine = lines.find(l => /^[\d,]+\s+followers$/i.test(l)) || "";
  const followers = followerLine.replace(/\s*followers$/i, "").trim();

  // ── Connection degree (1st / 2nd / 3rd) ──────────────────────────────────
  const degreeLine = lines.find(l => /^·\s*[123](st|nd|rd)$/i.test(l.trim())) || "";
  const connectionDegree = degreeLine.replace(/^·\s*/, "").trim() || "";

  // ── Mutual connections ────────────────────────────────────────────────────
  const mutualLine = lines.find(l => l.toLowerCase().includes("mutual connection")) || "";

  // ── Education ─────────────────────────────────────────────────────────────
  // Education logo lines appear in the intro card alongside company — pick any
  // that wasn't already used as the company and looks like an institution
  const eduKeywords = /university|college|institute|school|academy|polytechnic/i;
  const education = introLines.find(l =>
    eduKeywords.test(l) && l !== company && l.length > 3
  ) || "";

  // ── Connection buttons ────────────────────────────────────────────────────
  const btns = [...document.querySelectorAll("button")]
    .map(b => (b.innerText || "").trim().toLowerCase());
  const alreadyConnected = btns.some(b => b === "message") ? "Yes" : "No";
  const alreadyFollowing = btns.some(b => b.startsWith("following")) ? "Yes" : "No";

  // ── Region ────────────────────────────────────────────────────────────────
  const locStr = (location + " " + headline).toLowerCase();
  let region = "Other";
  if (/uae|dubai|abu dhabi|sharjah|ajman|united arab emirates/.test(locStr)) region = "UAE";
  else if (/new zealand|auckland|wellington|christchurch/.test(locStr)) region = "NZ";
  else if (/canada|ontario|british columbia|alberta|toronto|vancouver|calgary|montreal|ottawa/.test(locStr)) region = "Canada";

  // Append skills to about so Claude sees them
  const aboutFull = about + (skills ? `\n\nTop skills: ${skills}` : "");

  return {
    linkedin_url:       window.location.href.split("?")[0],
    name, headline, current_role: currentRole, company, region, location,
    about_section:      aboutFull,
    career_history:     careerLines.join(" | "),
    recent_activity:    recentActivity,
    already_connected:  alreadyConnected,
    already_following:  alreadyFollowing,
    skills,
    followers,
    connection_degree:  connectionDegree,
    mutual_connections: mutualLine,
    education,
    _debug_title:       document.title,
    _debug_lines:       lines.slice(0, 120),
  };
}

async function scrape() {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });

  if (!tab || !tab.url.includes("linkedin.com/in/")) {
    setStatus("Open a LinkedIn profile page first.", "error");
    return;
  }

  document.getElementById("page-url").textContent =
    tab.url.split("?")[0].replace("https://www.linkedin.com/in/", "");
  setStatus("Reading profile...", "info");

  try {
    const results = await chrome.scripting.executeScript({
      target: { tabId: tab.id },
      func: scrapeLinkedInPage,
    });

    if (!results || !results[0] || !results[0].result) {
      setStatus("Could not read page. Scroll down a bit to load the profile, then try again.", "error");
      return;
    }

    scrapedData = results[0].result;
    const d = scrapedData;
    console.log("[Outreach Saver] title:", d._debug_title);
    console.log("[Outreach Saver] first 60 lines:", d._debug_lines);

    fill("pv-name", d.name);
    fill("pv-region", d.region);
    fill("pv-degree", d.connection_degree);
    fill("pv-followers", d.followers ? `${d.followers} followers` : "");
    fill("pv-mutual", d.mutual_connections);
    fill("pv-education", d.education);
    fill("pv-role", [d.current_role, d.company].filter(Boolean).join(" @ "));
    fill("pv-headline", d.headline);
    fill("pv-about", d.about_section);
    fill("pv-career", d.career_history);
    fill("pv-skills", d.skills);
    fill("pv-activity", d.recent_activity !== "No recent activity visible" ? d.recent_activity : "");

    setStatus(
      d.name
        ? `Loaded: ${d.name}. Add goal & notes, then save.`
        : `Name not found. Page title was: "${d._debug_title}" — refresh the LinkedIn page and try again.`,
      d.name ? "ok" : "error"
    );
  } catch (err) {
    setStatus(`Error: ${err.message}`, "error");
  }
}

async function send(generateNow) {
  if (!scrapedData) { setStatus("Scrape a profile first", "error"); return; }

  const goal      = document.getElementById("inp-goal").value;
  const relevance = document.getElementById("inp-relevance").value.trim();
  const notes     = document.getElementById("inp-notes").value.trim();

  const payload = { ...scrapedData, goal, relevance_notes: relevance, extra_notes: notes, generate_now: generateNow };

  document.getElementById("btn-save").disabled = true;
  document.getElementById("btn-generate").disabled = true;
  setStatus(generateNow ? "Saving + generating (10-15s)..." : "Saving...", "info");

  try {
    const res  = await fetch(`${SERVER}/save`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const json = await res.json();
    if (json.status === "ok") {
      setStatus(
        generateNow
          ? `Done! Messages generated for ${scrapedData.name}.`
          : `Saved ${scrapedData.name} to tracker (row ${json.row}).`,
        "ok"
      );
    } else {
      setStatus(`Error: ${json.message || "unknown"}`, "error");
    }
  } catch (_) {
    setStatus("Cannot reach local server. Run: python local_server.py", "error");
  } finally {
    document.getElementById("btn-save").disabled = false;
    document.getElementById("btn-generate").disabled = false;
  }
}

document.getElementById("btn-save").addEventListener("click", () => send(false));
document.getElementById("btn-generate").addEventListener("click", () => send(true));

scrape();
