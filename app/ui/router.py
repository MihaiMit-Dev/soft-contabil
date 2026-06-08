"""Server-rendered UI for the FP&A layer (Jinja2).

In-memory only: the mapping table lives in a process-level dict keyed by id, so a
correction survives across requests without a database. This is the demo surface
over the real domain logic in app/semantic and app/planning — persistence and
HTMX partials come with the ingestion/persistence sprints.
"""

from decimal import Decimal, InvalidOperation
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from app.planning.models import Assumption, OutlookLine, Plan
from app.planning.service import accepta_assumptions, procent_efectiv
from app.semantic.mapper import HeuristicMapper
from app.semantic.models import ContSursa, MapareCont
from app.semantic.service import (
    aplica_corectie_manuala,
    construieste_tabel_mapare,
    statistici_mapare,
)
from app.ui.demo_data import (
    ASSUMPTIONS_DEMO_TEXT,
    PLAN_CANONIC_DEMO,
    SURSE_DEMO_TEXT,
)

templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))
router = APIRouter(tags=["ui"])

# Process-level demo store: tabel_id -> mapping rows. Not for production.
_TABELE: dict[str, list[MapareCont]] = {}


def _parse_surse(text: str) -> list[ContSursa]:
    """Parse a textarea of `cod | denumire | raport` lines into source accounts."""
    surse: list[ContSursa] = []
    for linie in text.splitlines():
        if not linie.strip():
            continue
        parti = [p.strip() for p in linie.split("|")]
        cod = parti[0] if parti else ""
        denumire = parti[1] if len(parti) > 1 else ""
        raport = parti[2] if len(parti) > 2 and parti[2] else "—"
        surse.append(ContSursa(cod_extern=cod, denumire=denumire, raport=raport))
    return surse


def _coduri_canonice() -> list[str]:
    return [c.cod for c in PLAN_CANONIC_DEMO]


def _construieste_si_stocheaza(surse_text: str) -> tuple[str, list[MapareCont]]:
    surse = _parse_surse(surse_text)
    mapper = HeuristicMapper(PLAN_CANONIC_DEMO)
    tabel = construieste_tabel_mapare(surse, PLAN_CANONIC_DEMO, mapper)
    tabel_id = uuid4().hex
    _TABELE[tabel_id] = tabel
    return tabel_id, tabel


def _denumire_canonic(cod: str | None) -> str:
    if cod is None:
        return ""
    for c in PLAN_CANONIC_DEMO:
        if c.cod == cod:
            return c.denumire
    return ""


def _ctx_mapare(request: Request, tabel_id: str, surse_text: str) -> dict[str, object]:
    tabel = _TABELE[tabel_id]
    randuri = [
        {
            "index": i,
            "mapare": m,
            "denumire_canonic": _denumire_canonic(m.cont_canonic_cod),
        }
        for i, m in enumerate(tabel)
    ]
    return {
        "request": request,
        "tabel_id": tabel_id,
        "surse_text": surse_text,
        "randuri": randuri,
        "coduri": _coduri_canonice(),
        "plan_canonic": PLAN_CANONIC_DEMO,
        "stats": statistici_mapare(tabel),
    }


@router.get("/", response_class=HTMLResponse)
async def index(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(request, "index.html", {"request": request})


@router.get("/mapare", response_class=HTMLResponse)
async def mapare_get(request: Request) -> HTMLResponse:
    tabel_id, _ = _construieste_si_stocheaza(SURSE_DEMO_TEXT)
    return templates.TemplateResponse(
        request, "mapare.html", _ctx_mapare(request, tabel_id, SURSE_DEMO_TEXT)
    )


@router.post("/mapare", response_class=HTMLResponse)
async def mapare_post(request: Request, surse: str = Form(...)) -> HTMLResponse:
    tabel_id, _ = _construieste_si_stocheaza(surse)
    return templates.TemplateResponse(
        request, "mapare.html", _ctx_mapare(request, tabel_id, surse)
    )


@router.post("/mapare/{tabel_id}/corectie", response_class=HTMLResponse)
async def mapare_corectie(
    request: Request,
    tabel_id: str,
    rand: int = Form(...),
    cont_canonic_cod: str = Form(...),
    surse_text: str = Form(...),
) -> HTMLResponse:
    tabel = _TABELE.get(tabel_id)
    if tabel is not None and 0 <= rand < len(tabel):
        tabel[rand] = aplica_corectie_manuala(tabel[rand], cont_canonic_cod=cont_canonic_cod)
    if tabel is None:
        tabel_id, _ = _construieste_si_stocheaza(surse_text)
    return templates.TemplateResponse(
        request, "mapare.html", _ctx_mapare(request, tabel_id, surse_text)
    )


def _parse_assumptions(text: str) -> tuple[list[Assumption], dict[str, Decimal]]:
    assumptions: list[Assumption] = []
    baze: dict[str, Decimal] = {}
    for linie in text.splitlines():
        if not linie.strip():
            continue
        parti = [p.strip() for p in linie.split("|")]
        if len(parti) < 3:
            continue
        metric = parti[0]
        try:
            baza = Decimal(parti[1])
            calculat = Decimal(parti[2])
            manual = Decimal(parti[3]) if len(parti) > 3 and parti[3] else None
        except (InvalidOperation, IndexError):
            continue
        assumptions.append(
            Assumption(metric=metric, procent_calculat=calculat, procent_manual=manual)
        )
        baze[metric] = baza
    return assumptions, baze


def _grid_outlook(outlook: list[OutlookLine], metrics: list[str]) -> list[dict[str, object]]:
    grid: list[dict[str, object]] = []
    for metric in metrics:
        valori = [Decimal("0")] * 12
        for ln in outlook:
            if ln.metric == metric:
                valori[ln.luna - 1] = ln.valoare
        grid.append({"metric": metric, "valori": valori, "total": sum(valori, Decimal("0"))})
    return grid


def _ctx_planning(
    request: Request, an: int, assumptions_text: str
) -> dict[str, object]:
    assumptions, baze = _parse_assumptions(assumptions_text)
    plan = Plan(an=an, assumptions=assumptions)
    randuri_assumptions = [
        {"assumption": a, "efectiv": procent_efectiv(a)} for a in assumptions
    ]
    grid: list[dict[str, object]] = []
    eroare: str | None = None
    if assumptions:
        try:
            outlook = accepta_assumptions(plan, baze)
            grid = _grid_outlook(outlook, [a.metric for a in assumptions])
        except KeyError as exc:  # pragma: no cover - guarded by parser
            eroare = f"Lipsește valoarea de bază pentru: {exc}"
    return {
        "request": request,
        "an": an,
        "assumptions_text": assumptions_text,
        "randuri_assumptions": randuri_assumptions,
        "grid": grid,
        "luni": list(range(1, 13)),
        "eroare": eroare,
    }


@router.get("/planning", response_class=HTMLResponse)
async def planning_get(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        request, "planning.html", _ctx_planning(request, 2026, ASSUMPTIONS_DEMO_TEXT)
    )


@router.post("/planning", response_class=HTMLResponse)
async def planning_post(
    request: Request,
    an: int = Form(2026),
    assumptions: str = Form(...),
) -> HTMLResponse:
    return templates.TemplateResponse(
        request, "planning.html", _ctx_planning(request, an, assumptions)
    )
