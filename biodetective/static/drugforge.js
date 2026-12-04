(function () {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const form = $("compoundForm");
  const input = $("compoundQuery");
  const type = $("queryType");
  const button = $("searchButton");
  const status = $("searchStatus");
  const results = $("searchResults");
  const THEME_KEY = "biodetective.web.theme.v1";

  function node(tag, className, content) {
    const element = document.createElement(tag);
    if (className) element.className = className;
    if (content !== undefined) element.textContent = String(content);
    return element;
  }

  function externalLink(text, url) {
    const link = node("a", "dfx-text-link", text + " ↗");
    link.href = url;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    return link;
  }

  function showStatus(message, isError) {
    status.hidden = false;
    status.textContent = message;
    status.classList.toggle("dfx-error", Boolean(isError));
  }

  function property(container, label, value) {
    const cell = node("div", "dfx-property");
    cell.append(node("small", "", label), node("strong", "", value === null || value === undefined || value === "" ? "—" : value));
    container.appendChild(cell);
  }

  async function api(path, payload) {
    const response = await fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.detail || data.error || "The compound lookup failed.");
    return data;
  }

  function renderDatabaseRecords(result, holder) {
    const pubchem = result.pubchem || {};
    const chembl = result.chembl || {};
    const pubchemCard = node("section", "dfx-db-card");
    const pubchemHead = node("div", "dfx-db-head");
    pubchemHead.append(node("span", "", "PUBCHEM"), node("span", "", pubchem.properties ? "MATCH" : pubchem.status === "unavailable" ? "UNAVAILABLE" : "NO MATCH"));
    pubchemCard.appendChild(pubchemHead);
    if (pubchem.properties) {
      const props = pubchem.properties;
      const grid = node("div", "dfx-property-list");
      property(grid, "Formula", props.MolecularFormula);
      property(grid, "Molecular weight", props.MolecularWeight ? props.MolecularWeight + " Da" : "—");
      property(grid, "XLogP", props.XLogP);
      property(grid, "InChIKey", props.InChIKey);
      pubchemCard.append(grid, externalLink("View PubChem record", "https://pubchem.ncbi.nlm.nih.gov/compound/" + encodeURIComponent(String(props.CID || ""))));
    } else {
      pubchemCard.appendChild(node("p", "dfx-muted", pubchem.error || "No matching PubChem record was returned."));
    }
    holder.appendChild(pubchemCard);

    const molecules = Array.isArray(chembl.molecules) ? chembl.molecules.slice(0, 3) : [];
    const chemblCard = node("section", "dfx-db-card");
    const chemblHead = node("div", "dfx-db-head");
    chemblHead.append(node("span", "", "CHEMBL"), node("span", "", molecules.length ? molecules.length + " MATCHES" : chembl.status === "unavailable" ? "UNAVAILABLE" : "NO MATCH"));
    chemblCard.appendChild(chemblHead);
    if (molecules.length) {
      const list = node("div", "dfx-record-list");
      molecules.forEach((item) => {
        const row = node("div", "dfx-record");
        const copy = node("div");
        const id = String(item.molecule_chembl_id || "");
        copy.append(node("strong", "", item.pref_name || "Unnamed molecule"), node("small", "", id));
        row.append(copy, externalLink("Open", "https://www.ebi.ac.uk/chembl/web_components/explore/compound/" + encodeURIComponent(id)));
        list.appendChild(row);
      });
      chemblCard.appendChild(list);
    } else {
      chemblCard.appendChild(node("p", "dfx-muted", chembl.error || "No matching ChEMBL molecule was returned."));
    }
    holder.appendChild(chemblCard);
  }

  function makeResearchUrl(name, identifiers) {
    const summary = [name, identifiers].filter(Boolean).join(" · ").slice(0, 240);
    return "/?research_compound=" + encodeURIComponent(summary);
  }

  async function loadActivities(chemblId, activityHolder, activityButton) {
    activityButton.disabled = true;
    activityButton.textContent = "Loading assay records…";
    activityHolder.replaceChildren();
    try {
      const data = await api("/api/drugforge/activities", { chembl_id: chemblId });
      if (!Array.isArray(data.activities) || !data.activities.length) {
        activityHolder.appendChild(node("p", "dfx-muted", "No qualifying IC50, EC50, Ki, Kd, or potency records were returned."));
        return;
      }
      const wrap = node("div", "dfx-activity-wrap");
      const table = node("table", "dfx-activity-table");
      const head = document.createElement("thead");
      const headRow = document.createElement("tr");
      ["Target / organism", "Assay", "Reported value", "Source"].forEach((label) => headRow.appendChild(node("th", "", label)));
      head.appendChild(headRow);
      const body = document.createElement("tbody");
      data.activities.forEach((item) => {
        const row = document.createElement("tr");
        const target = [item.target_pref_name || item.target_chembl_id || "Not assigned", item.target_organism].filter(Boolean).join(" · ");
        const value = [item.standard_relation, item.standard_value, item.standard_units].filter(Boolean).join(" ");
        const source = item.document_chembl_id || "";
        [target, item.standard_type || "—", value || "—"].forEach((valueText) => row.appendChild(node("td", "", valueText)));
        const sourceCell = document.createElement("td");
        if (source) sourceCell.appendChild(externalLink(source + (item.document_year ? " · " + item.document_year : ""), "https://www.ebi.ac.uk/chembl/web_components/explore/document/" + encodeURIComponent(source)));
        else sourceCell.textContent = item.document_year || "—";
        row.appendChild(sourceCell);
        body.appendChild(row);
      });
      table.append(head, body);
      wrap.appendChild(table);
      activityHolder.append(wrap, node("p", "dfx-muted", "Showing up to 20 records. Assay values depend on assay design, target, organism, relation, and units; they do not establish clinical efficacy."));
    } catch (error) {
      activityHolder.appendChild(node("p", "dfx-muted dfx-error", error.message));
    } finally {
      activityButton.disabled = false;
      activityButton.textContent = "Refresh ChEMBL assay records";
    }
  }

  function renderResult(result) {
    results.replaceChildren();
    const pubchemFound = Boolean(result.pubchem && result.pubchem.properties);
    const chemblMolecules = result.chembl && Array.isArray(result.chembl.molecules) ? result.chembl.molecules : [];
    const found = pubchemFound || chemblMolecules.length > 0;
    if (!found) {
      const unavailable = [result.pubchem, result.chembl].some((source) => source && source.status === "unavailable");
      results.appendChild(node("div", "dfx-empty", unavailable ? "Public compound sources are temporarily unavailable. Try again shortly." : "No matching record found. Try a common name, synonym, or valid SMILES string."));
      return;
    }

    const molecule = result.molecule || null;
    const pubchemProps = (result.pubchem && result.pubchem.properties) || {};
    const resolvedName = (molecule && molecule.name) || pubchemProps.Title || (chemblMolecules[0] && chemblMolecules[0].pref_name) || result.query;
    const identifiers = [pubchemProps.CID ? "PubChem CID " + pubchemProps.CID : "", chemblMolecules[0] && chemblMolecules[0].molecule_chembl_id].filter(Boolean).join(" · ");
    const heading = node("div", "dfx-result-heading");
    const headingCopy = node("div");
    headingCopy.append(node("div", "dfx-overline", "SEARCH RESULTS · " + String(result.query_type || "AUTO-DETECT").toUpperCase()), node("h2", "", resolvedName), node("p", "", "Query: " + result.query));
    heading.appendChild(headingCopy);
    if (identifiers) heading.appendChild(node("span", "dfx-source-badge", identifiers));
    results.appendChild(heading);

    const grid = node("div", "dfx-result-grid");
    const records = node("article", "dfx-panel");
    records.appendChild(node("h3", "", "Public compound records"));
    renderDatabaseRecords(result, records);
    const activityButtons = [];
    chemblMolecules.slice(0, 3).forEach((item) => {
      const id = String(item.molecule_chembl_id || "");
      if (!/^CHEMBL[0-9A-Z]{1,18}$/.test(id)) return;
      const button = node("button", "dfx-action", "Load ChEMBL assay records · " + id);
      button.type = "button";
      const holder = node("div", "dfx-activities");
      button.addEventListener("click", () => loadActivities(id, holder, button));
      activityButtons.push({ button, holder });
    });
    activityButtons.forEach((item) => records.append(item.button, item.holder));
    grid.appendChild(records);

    const structure = node("article", "dfx-panel");
    if (molecule && molecule.properties) {
      const title = node("div", "dfx-molecule-title");
      const titleCopy = node("div");
      titleCopy.append(node("h3", "", "Molecular descriptors"), node("p", "", "RDKit computed properties · one generated conformer"));
      const checks = molecule.checks || {};
      const passed = Object.values(checks).filter(Boolean).length;
      title.append(titleCopy, node("span", "dfx-chip", passed + " / " + Object.keys(checks).length + " broad thresholds"));
      structure.appendChild(title);
      const props = molecule.properties;
      const descriptors = node("div", "dfx-property-list");
      [["Formula", props.Formula], ["Molecular weight", props["Molecular weight"] ? props["Molecular weight"] + " Da" : "—"], ["cLogP", props.cLogP], ["H-bond donors", props["H-bond donors"]], ["H-bond acceptors", props["H-bond acceptors"]], ["TPSA", props.TPSA ? props.TPSA + " Å²" : "—"], ["Rotatable bonds", props["Rotatable bonds"]], ["Heavy atoms", props["Heavy atoms"]]].forEach((pair) => property(descriptors, pair[0], pair[1]));
      structure.appendChild(descriptors);
      structure.appendChild(node("p", "dfx-checks", "Threshold checks are a simple property screen. Passing them is not a prediction of potency, binding, selectivity, safety, or developability."));
      structure.appendChild(node("div", "dfx-smiles", molecule.smiles || "No canonical SMILES was returned."));
      const actions = node("div", "dfx-actions");
      const research = node("a", "dfx-action primary", "Draft literature question in BioDetective →");
      research.href = makeResearchUrl(resolvedName, identifiers);
      actions.appendChild(research);
      const full = node("a", "dfx-action", "Open full DrugForge ↗");
      full.href = "https://drugforge.onrender.com/";
      full.target = "_blank";
      full.rel = "noopener noreferrer";
      actions.appendChild(full);
      structure.appendChild(actions);
      if (result.analysis_error) structure.appendChild(node("p", "dfx-muted dfx-error", result.analysis_error));
    } else {
      structure.append(node("h3", "", "Structure analysis"), node("p", "dfx-muted", "A database record was found, but no usable canonical SMILES was available for descriptor analysis."));
      const full = node("a", "dfx-action", "Open full DrugForge ↗");
      full.href = "https://drugforge.onrender.com/";
      full.target = "_blank";
      full.rel = "noopener noreferrer";
      structure.appendChild(full);
    }
    grid.appendChild(structure);
    results.appendChild(grid);
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const query = input.value.trim();
    if (!query) return;
    button.disabled = true;
    button.querySelector("span").textContent = "Searching…";
    results.replaceChildren();
    showStatus("Searching PubChem and ChEMBL through DrugForge…", false);
    try {
      const result = await api("/api/drugforge/search", { query, query_type: type.value });
      renderResult(result);
      showStatus("Lookup complete. These records are candidates for review, not proof of biological activity.", false);
    } catch (error) {
      showStatus(error.message, true);
      results.replaceChildren();
    } finally {
      button.disabled = false;
      button.querySelector("span").textContent = "Search records";
    }
  });

  let savedTheme = "light";
  try { savedTheme = localStorage.getItem(THEME_KEY) || "light"; } catch (_error) { /* Keep light appearance. */ }
  document.documentElement.dataset.theme = savedTheme === "dark" ? "dark" : "light";
  $("dfxTheme").addEventListener("click", () => {
    const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    try { localStorage.setItem(THEME_KEY, next); } catch (_error) { /* Theme still applies until the page closes. */ }
    document.querySelector('meta[name="theme-color"]').content = next === "dark" ? "#212121" : "#ffffff";
  });
}());
