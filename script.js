const LOCATION_LABELS = {
    BR: "Brasil",
    N: "Região Norte", NE: "Região Nordeste", SDE: "Região Sudeste",
    S: "Região Sul", CO: "Região Centro-Oeste",
    AC: "Acre", AL: "Alagoas", AP: "Amapá", AM: "Amazonas",
    BA: "Bahia", CE: "Ceará", DF: "Distrito Federal", ES: "Espírito Santo",
    GO: "Goiás", MA: "Maranhão", MT: "Mato Grosso", MS: "Mato Grosso do Sul",
    MG: "Minas Gerais", PA: "Pará", PB: "Paraíba", PR: "Paraná",
    PE: "Pernambuco", PI: "Piauí", RJ: "Rio de Janeiro", RN: "Rio Grande do Norte",
    RS: "Rio Grande do Sul", RO: "Rondônia", RR: "Roraima", SC: "Santa Catarina",
    SP: "São Paulo", SE: "Sergipe", TO: "Tocantins",
};

const AGE_LABELS = {
    todos:        "0 a 19 anos",
    crianca_0_9:  "0 a 9 anos",
    crianca_0_4:  "0 a 4 anos",
    crianca_5_9:  "5 a 9 anos",
    crianca_0_6m: "menos de 6 meses",
    crianca_0_2:  "menos de 2 anos",
    crianca_6m_2: "6 meses a 1 ano",
    crianca_6m_5: "6 meses a 4 anos",
    crianca_2_4:  "2 a 4 anos",
    crianca_5_6:  "5 a 6 anos",
    crianca_7_9:  "7 a 9 anos",
    adolescente:  "10 a 19 anos",
};

const EXCESSO_SUBTITLE = {
    adolescente: "Sobrepeso + Obesidade + Obesidade Grave",
};

let sisvanData = null;

function formatBR(n) {
    return n.toLocaleString("pt-BR");
}

function animateValue(el, targetPct, duration = 1800) {
    let startTs = null;
    const start = parseFloat(el.textContent) || 0;

    function step(ts) {
        if (!startTs) startTs = ts;
        const progress = Math.min((ts - startTs) / duration, 1);
        const ease = 1 - Math.pow(1 - progress, 4);
        const current = start + (targetPct - start) * ease;
        el.textContent = Math.round(current) + "%";
        if (progress < 1) requestAnimationFrame(step);
        else el.textContent = Math.round(targetPct) + "%";
    }
    requestAnimationFrame(step);
}

function getLocationName(local) {
    return LOCATION_LABELS[local] || local;
}

function updateDisplay(data, local, faixa, ano) {
    const locLabel = getLocationName(local);
    const ageLabel = AGE_LABELS[faixa] || faixa;
    const localUpper = locLabel.toUpperCase();

    // Title
    document.getElementById("title-context").textContent =
        `- ${localUpper} - ${ano}`;

    const desnut = data.desnutricao_pct ?? 0;
    const eutrofia = data.eutrofia_pct ?? 0;
    const excesso = data.excesso_pct ?? 0;
    const total = data.total ?? 0;
    const nDesnut = data.desnutricao ?? 0;
    const nEutrofia = data.eutrofia ?? 0;
    const nExcesso = data.excesso ?? 0;
    const ratio = desnut > 0 ? Math.round(100 / desnut) : "—";
    const ratioE = eutrofia > 0 ? Math.round(100 / eutrofia) : "—";
    const ratioX = excesso > 0 ? Math.round(100 / excesso) : "—";

    // Animate percentages
    animateValue(document.getElementById("val-desnutricao"), desnut);
    animateValue(document.getElementById("val-eutrofia"), eutrofia);
    animateValue(document.getElementById("val-excesso"), excesso);

    // Descriptions
    document.getElementById("desc-desnutricao").textContent =
        `${desnut > 0 ? ratio : "–"} em cada 100 pessoas de ${ageLabel}.`;
    document.getElementById("desc-eutrofia").textContent =
        `${eutrofia > 0 ? ratioE : "–"} em cada 100 pessoas de ${ageLabel}.`;
    document.getElementById("desc-excesso").textContent =
        `${excesso > 0 ? ratioX : "–"} em cada 100 pessoas de ${ageLabel}.`;

    // Source texts
    document.getElementById("src-desnutricao").innerHTML =
        `De acordo com o SISVAN, em ${ano} foram registradas <strong>${formatBR(nDesnut)}</strong> pessoas com risco de desnutrição – ${locLabel}.`;
    document.getElementById("src-eutrofia").innerHTML =
        `De acordo com o SISVAN, em ${ano} foram registradas <strong>${formatBR(nEutrofia)}</strong> pessoas com IMC adequado para a sua idade – ${locLabel}.`;
    document.getElementById("src-excesso").innerHTML =
        `De acordo com o SISVAN, em ${ano} foram registradas <strong>${formatBR(nExcesso)}</strong> pessoas com excesso de peso – ${locLabel}.`;

    // Excesso subtitle: adolescente has different categories; all others are crianças
    document.getElementById("subtitle-excesso").textContent =
        EXCESSO_SUBTITLE[faixa] ?? "Risco de Sobrepeso + Sobrepeso + Obesidade";

    // Coverage banner
    document.getElementById("banner-title").textContent =
        `Total acompanhado pelo SISVAN em ${ano} – ${locLabel} (${ageLabel})`;
    document.getElementById("val-cobertura").textContent = formatBR(total);
    document.getElementById("banner-desc").textContent =
        `pessoas monitoradas pelo SISVAN na faixa etária selecionada.`;
}

function applyFilters() {
    if (!sisvanData) return;

    const local = document.getElementById("filter-local").value;
    const faixa = document.getElementById("filter-faixa").value;
    const ano = document.getElementById("filter-ano").value;
    const sexo = document.getElementById("filter-sexo").value;
    const raca = document.getElementById("filter-raca").value;

    const notice = document.getElementById("filter-notice");
    const hasRestriction = sexo !== "todos" || raca !== "todos";
    if (notice) notice.style.display = hasRestriction ? "block" : "none";

    const byAge = sisvanData[faixa];
    if (!byAge) return;

    // SISVAN public report only provides aggregated (todos) data for sex and race
    const data = byAge.todos?.[local];
    if (!data || !data.total) {
        console.warn(`No data for local=${local}, faixa=${faixa}`);
        return;
    }

    updateDisplay(data, local, faixa, ano);
}

document.addEventListener("DOMContentLoaded", () => {
    const loading = document.getElementById("loading-overlay");
    const dataSection = document.getElementById("data-section");

    loading.classList.add("visible");
    dataSection.style.visibility = "hidden";

    fetch("data/sisvan_2025.json")
        .then((r) => r.json())
        .then((json) => {
            sisvanData = json;
            loading.classList.remove("visible");
            dataSection.style.visibility = "visible";

            // Wire up all filter changes
            ["filter-local", "filter-faixa", "filter-sexo", "filter-raca", "filter-ano"].forEach((id) => {
                document.getElementById(id).addEventListener("change", applyFilters);
            });

            // Initial render
            applyFilters();
        })
        .catch((err) => {
            loading.textContent = "Erro ao carregar dados. Execute: python scripts/fetch_panorama.py";
            console.error(err);
        });
});
