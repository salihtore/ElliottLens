"""P36.1: rule text of R-PIV-5 (range analysis scale) and R-TRI-2 (root triangle), and the code.

The human decided both (2026-12-20). The sentences are pinned so a silent edit is caught.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from itertools import pairwise
from pathlib import Path

import pytest

from elliottlens.pivots.scale_selection import select_range_scale
from elliottlens.pivots.types import Pivot
from elliottlens.rules import RuleId
from elliottlens.validators.triangle import is_triangle
from elliottlens.validators.types import Leg, StructureKind, Wave, WavePosition

RULES_DOC = Path(__file__).resolve().parent.parent / "docs" / "elliott_rules.md"
R_PIV_5_RANGE = (
    " Aralık analizi istisnası: kullanıcının seçtiği aralık analiz edilirken (kullanıcı N "
    "vermediyse) N = max(2, ⌊seçimin mum sayısı / 25⌋), en çok 5 kullanılır. Seçimin iki "
    "yanındaki pay mumları bu sayıya girmez. Seçim en az 20 mumdur; daha kısa seçim analiz "
    "edilmez. Canlı analiz ve oturumlarda istisna uygulanmaz."
)
R_PIV_5_NINE = (  # P47 (human decision, 2026-12-22)
    " Aralık analizi otomatik N'ye ek olarak N = 9 ile de yapılır; aynı yapı ve noktalar tek "
    "sayımdır, liste R-DEC-6 ile sıralanır."
)
R_PIV_5_ENDS = (  # P54 (human decision, 2026-12-22), in place of the P53 sentences
    " Aralık analizinde başlangıç ve bitiş seçimin dışına çıkmaz. Başlangıç, seçilen başa en yakın "
    "gerçek dönüştür ve yönü belirler: dipse yukarı, tepeyse aşağı sayılır. Bitiş, seçimin son "
    "%10'undaki ters uçtur; orada gerçek dönüş yoksa son %25'ine bakılır. Bitiş, yukarı sayımda "
    "başlangıçtan yüksek, aşağı sayımda alçak olmalıdır; son %25'te böyle bir gerçek dönüş yoksa bu "
    "başlangıç atlanır, sonraki gerçek dönüşe geçilir. Her sayım bu başlangıçtan başlamak "
    "zorundadır. Bitişe varmadan biten sayımlar ayrı bölümde verilir."
)
R_TRI_2_ROOT = (
    " Konumu bilinmeyen kökte üçgene izin verilmez. İki istisna: (1) aralık analizinde kökteki "
    "üçgen geçerlidir ve \"olası 4/B/X\" olarak işaretlenir; (2) etiket denetiminde kullanıcının "
    "kökteki üçgen etiketi ihlal sayılmaz. Canlı analiz ve oturumlarda istisna uygulanmaz. "
    "Üçgenle biten kombo kökte her yerde yasaktır (R-CMB-4)."
)


def _bullet(rule_id: str) -> str:
    lines = RULES_DOC.read_text(encoding="utf-8").splitlines()
    found = [line for line in lines if line.startswith(f"- **{rule_id}**")]
    assert len(found) == 1
    return found[0]


def test_the_two_bullets_end_with_the_decided_text() -> None:
    assert _bullet("R-PIV-5").endswith(R_PIV_5_RANGE + R_PIV_5_NINE + R_PIV_5_ENDS)
    assert _bullet("R-TRI-2").endswith(R_TRI_2_ROOT)


def test_r_meas_2_names_the_legs_r_uc_5_judges() -> None:
    """Human decision P54: three-wave legs too in a range analysis; the engine did so already."""
    assert (
        "Bacağın içindeki daha uç bir fiyat ihlal sayılmaz (5 dalgalı bacakta, aralık analizinde "
        "3 dalgalı bacakta da, ayrıca R-UC-5 uygulanır)."
    ) in _bullet("R-MEAS-2")


@pytest.mark.parametrize(
    ("candles", "n"),
    [(1, 2), (49, 2), (74, 2), (75, 3), (99, 3), (100, 4), (124, 4), (125, 5), (150, 5), (2000, 5)],
)
def test_range_scale_follows_the_selection_length(candles: int, n: int) -> None:
    """R-PIV-5: max(2, floor(candles / 25)), at most 5."""
    assert select_range_scale(candles) == n


def test_range_scale_rejects_an_empty_selection() -> None:
    with pytest.raises(ValueError, match="R-PIV-5"):
        select_range_scale(0)


def _triangle(prices: tuple[float, ...], position: WavePosition | None = None) -> Wave:
    start = datetime(2026, 1, 1, tzinfo=UTC)
    pivots = [
        Pivot(10 * i, start + timedelta(hours=i), price, "H" if i % 2 == 0 else "L", 2)
        for i, price in enumerate(prices)
    ]
    legs = tuple(
        Leg(start=a, end=b, structure=StructureKind.ZIGZAG)
        for a, b in pairwise(pivots)
    )
    return Wave(legs=legs, position=position)


VALID = (100.0, 80.0, 96.0, 84.0, 92.0, 86.0)


def test_root_triangle_needs_the_explicit_permission() -> None:
    """R-TRI-2: unknown position passes only with ``allow_root``."""
    refused = is_triangle(_triangle(VALID))
    assert refused.rule_ids == (RuleId.R_TRI_2,)
    assert is_triangle(_triangle(VALID), allow_root=True).valid


@pytest.mark.parametrize("position", [WavePosition.WAVE_2, WavePosition.WAVE_A, WavePosition.WAVE_W])
def test_the_permission_never_opens_a_known_forbidden_position(position: WavePosition) -> None:
    result = is_triangle(_triangle(VALID, position), allow_root=True)
    assert result.rule_ids == (RuleId.R_TRI_2,)


def test_the_permission_keeps_the_geometry_rules() -> None:
    """R-TRI-1 holds at the root too: an expanding triangle stays invalid."""
    result = is_triangle(_triangle((100.0, 80.0, 96.0, 76.0, 100.0, 72.0)), allow_root=True)
    assert RuleId.R_TRI_1 in result.rule_ids and RuleId.R_TRI_2 not in result.rule_ids
