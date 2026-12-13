"""
Cria os 8 documentos internos da Velvera em PDF.

Eles foram inventados para o curso: completam os documentos públicos com coisas que só
os atendentes podem ver (boletins, preços de peças, limites de aprovação...).
Os PDFs já vêm no repositório. Rode só se quiser recriar:

    uv run python -m scripts.criar_internos
"""

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.config import PASTA_DADOS

PASTA = PASTA_DADOS / "pdfs" / "internos"
ESTILO = getSampleStyleSheet()


def criar_pdf(nome: str, titulo: str, secoes: dict[str, list[str]], tabela: list[list[str]] | None = None) -> None:
    partes = [Paragraph(titulo, ESTILO["Title"])]
    for secao, linhas in secoes.items():
        partes.append(Paragraph(secao, ESTILO["Heading2"]))
        partes += [Paragraph(linha, ESTILO["BodyText"]) for linha in linhas]
        partes.append(Spacer(1, 8))
    if tabela:
        grade = Table(tabela, hAlign="LEFT")
        grade.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("BACKGROUND", (0, 0), (-1, 0), colors.whitesmoke),
                ]
            )
        )
        partes.append(grade)
    # invariant=1 faz o PDF sair igual toda vez (sem data de criação dentro)
    SimpleDocTemplate(str(PASTA / f"{nome}.pdf"), pagesize=A4, invariant=1).build(partes)


def main() -> None:
    PASTA.mkdir(parents=True, exist_ok=True)

    criar_pdf(
        "warranty_handbook_2023",
        "Warranty Handbook 2023",
        {
            "Coverage": [
                "Smartphones: standard warranty of 12 months.",
                "Tablets: standard warranty of 12 months.",
                "Battery: covered for 6 months.",
            ],
            "Registration": ["Registering the product in the app does not extend the warranty."],
        },
    )
    criar_pdf(
        "warranty_handbook_2026",
        "Warranty Handbook 2026",
        {
            "Coverage": [
                "Smartphones: standard warranty of 24 months.",
                "Tablets: standard warranty of 24 months.",
                "Battery: covered for 18 months if capacity drops below 80%.",
            ],
            "Registration": ["Registering in the Velvera App within 30 days adds 3 months of warranty."],
        },
    )
    criar_pdf(
        "escalation_matrix",
        "Escalation Matrix",
        {"Safety": ["Swollen battery: stop the repair and call the Safety Desk within 1 hour."]},
        [
            ["Case", "Escalate to", "Deadline"],
            ["Data loss after repair", "Data Team", "4 hours"],
            ["Third repair for the same defect", "Quality Team", "1 business day"],
            ["Legal threat", "Legal Desk", "2 hours"],
        ],
    )
    criar_pdf(
        "spare_parts_prices",
        "Spare Parts Prices",
        {"Parts": ["Prices for authorized service centers. Do not share with customers."]},
        [
            ["Part code", "Part", "Model", "Price (INR)", "Lead time"],
            ["VP-101", "Display assembly", "Velvera One Pro", "14,200", "3 days"],
            ["VP-102", "Display assembly", "Velvera Edge", "9,800", "5 days"],
            ["VP-201", "Battery", "Velvera One Pro", "3,100", "2 days"],
            ["VP-202", "Battery", "Velvera Edge", "2,700", "2 days"],
            ["VP-301", "Charging port", "Velvera Nexus", "1,900", "4 days"],
            ["VP-401", "Watch strap", "Velvera Watch", "900", "1 day"],
        ],
    )
    criar_pdf(
        "service_bulletin_sb014",
        "Service Bulletin SB-014",
        {
            "Product": ["Velvera Edge"],
            "Symptom": ["The phone stops charging at 80 percent."],
            "Cause": ["Charging firmware 6.0.1."],
            "Fix": [
                "Install firmware 6.0.3 and restart the phone twice.",
                "Do not replace the battery before updating the firmware.",
                "Estimated service time: 25 minutes.",
            ],
        },
    )
    criar_pdf(
        "known_issues",
        "Known Issues",
        {
            "Velvera Pad": ["Stylus disconnects after standby. Workaround: turn Bluetooth off for 10 seconds."],
            "Velvera Watch": ["Sleep data is missing after a time zone change. It returns after the next sync."],
            "Velvera Nexus": [
                "Camera freezes in 8K mode above 40 degrees Celsius. Let the phone cool for 15 minutes."
            ],
        },
    )
    criar_pdf(
        "goodwill_limits",
        "Goodwill Limits",
        {
            "Approval": [
                "Level 2 agents can approve goodwill repairs up to INR 5,000.",
                "Managers can approve up to INR 15,000.",
                "Above that, the regional director must approve.",
            ]
        },
    )
    criar_pdf(
        "watch_battery_campaign",
        "Watch Battery Campaign",
        {
            "Confidential": ["Confidential until the public announcement."],
            "Scope": ["Velvera Watch units with serial numbers starting with VW7."],
            "Action": ["Replace the battery free of charge. The campaign starts on 2027-02-15."],
        },
    )
    print(f"{len(list(PASTA.glob('*.pdf')))} documentos internos em {PASTA}")


if __name__ == "__main__":
    main()
