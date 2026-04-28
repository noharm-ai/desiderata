#!/usr/bin/env python3
"""Explore SISVAN portal filters using Playwright - JS-driven interaction."""
from playwright.sync_api import sync_playwright

URL = "https://sisaps.saude.gov.br/sisvan/relatoriopublico/index"


def set_select_js(page, selector, value):
    """Set select value via jQuery (bypasses Bootstrap Select visibility)."""
    page.evaluate(
        """([sel, val]) => {
            const el = document.querySelector(sel);
            if (!el) return;
            el.value = val;
            // Trigger jQuery change event (used by the page's JS)
            if (window.jQuery) {
                window.jQuery(el).trigger('change');
            } else {
                el.dispatchEvent(new Event('change', {bubbles: true}));
            }
        }""",
        [selector, value]
    )


def get_options(page, selector):
    return page.evaluate(
        """(sel) => {
            const el = document.querySelector(sel);
            if (!el) return null;
            return Array.from(el.options).map(o => ({
                value: o.value,
                text: o.text.trim(),
                disabled: o.disabled
            }));
        }""",
        selector
    )


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(URL, wait_until="domcontentloaded", timeout=30000)
        page.wait_for_timeout(2000)

        # --- Static options ---
        print("=== nu_ciclo_vida ===")
        ciclos = get_options(page, "select[name='nu_ciclo_vida']")
        for o in ciclos:
            print(f"  {o['value']!r:4} → {o['text']}")

        print("\n=== nu_idade_inicio (estático) ===")
        ini_static = get_options(page, "#nu_idade_inicio")
        for o in ini_static:
            print(f"  {o['value']!r:4} → {o['text']}")

        # --- Interaction: set ciclo_vida and check indices ---
        print("\n=== Índices disponíveis por ciclo de vida ===")
        for ciclo in [o for o in ciclos if o['value']]:
            set_select_js(page, "select[name='nu_ciclo_vida']", ciclo['value'])
            page.wait_for_timeout(400)

            cri = get_options(page, "#nu_indice_cri") or []
            ado = get_options(page, "select[name='nu_indice_ado']") or []
            print(f"\n  Ciclo {ciclo['value']} ({ciclo['text']}):")
            if cri:
                for o in cri:
                    status = "❌" if o['disabled'] else "✓"
                    print(f"    nu_indice_cri {o['value']} {status} {o['text']}")
            if ado:
                for o in ado:
                    status = "❌" if o['disabled'] else "✓"
                    print(f"    nu_indice_ado {o['value']} {status} {o['text']}")

        # --- Set ciclo=CRIANÇA, then test each nu_idade_inicio ---
        set_select_js(page, "select[name='nu_ciclo_vida']", "1")
        page.wait_for_timeout(400)

        print("\n=== Mapeamento nu_idade_inicio → nu_idade_fim + índices (CRIANÇA) ===")
        for start in [o for o in ini_static if o['value']]:
            set_select_js(page, "#nu_idade_inicio", start['value'])
            page.wait_for_timeout(600)

            fim = get_options(page, "#nu_idade_fim") or []
            cri = get_options(page, "#nu_indice_cri") or []

            fim_valid = [(o['value'], o['text']) for o in fim if o['value'] and o['value'] != '-SELECIONE-']
            cri_status = [(o['value'], o['text'], "❌" if o['disabled'] else "✓") for o in cri]

            print(f"\n  inicio={start['value']!r} ({start['text']}):")
            print(f"    fim disponíveis: {fim_valid}")
            print(f"    índices: {cri_status}")

        browser.close()


if __name__ == "__main__":
    main()
