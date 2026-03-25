"""Métricas en memoria y resumen al cierre."""
from dataclasses import dataclass, field


@dataclass
class Metrics:
    """Contadores en memoria para el resumen al shutdown."""

    signals_detected: int = 0
    operations_demo: int = 0
    operations_real: int = 0
    operations_simulated: int = 0
    no_signal_count: int = 0
    discarded_confidence: int = 0
    balance_insufficient: int = 0
    wins: int = 0
    losses: int = 0
    total_profit: float = 0.0
    errors: list[str] = field(default_factory=list)

    def record_signal(self) -> None:
        self.signals_detected += 1

    def record_no_signal(self) -> None:
        self.no_signal_count += 1

    def record_discarded_confidence(self) -> None:
        self.discarded_confidence += 1

    def record_balance_insufficient(self) -> None:
        self.balance_insufficient += 1

    def record_operation(
        self,
        demo: bool = False,
        simulated: bool = False,
        success: bool = True,
        error: str | None = None,
        win: bool | None = None,
        profit: float | None = None,
    ) -> None:
        if simulated:
            self.operations_simulated += 1
        elif demo:
            self.operations_demo += 1
        else:
            self.operations_real += 1
        if error:
            self.errors.append(error)
        if win is True:
            self.wins += 1
        elif win is False:
            self.losses += 1
        if profit is not None:
            self.total_profit += profit

    def record_error(self, msg: str) -> None:
        self.errors.append(msg)

    def get_summary(self) -> str:
        total_ops = self.operations_demo + self.operations_real + self.operations_simulated
        decided = self.wins + self.losses
        win_rate = (self.wins / decided * 100) if decided > 0 else 0.0
        lines = [
            "--- Resumen ---",
            f"Señales detectadas: {self.signals_detected}",
            f"Mensajes no señal: {self.no_signal_count}",
            f"Descartadas por confianza: {self.discarded_confidence}",
            f"Balance insuficiente: {self.balance_insufficient}",
            f"Operaciones ejecutadas: {total_ops} (demo={self.operations_demo} real={self.operations_real} sim={self.operations_simulated})",
            f"Wins: {self.wins}, Losses: {self.losses}, Win rate: {win_rate:.1f}%",
            f"Profit: {self.total_profit:+.2f}",
        ]
        if self.errors:
            lines.append(f"Errores: {len(self.errors)}")
            for e in self.errors[:10]:
                lines.append(f"  - {e}")
            if len(self.errors) > 10:
                lines.append(f"  ... y {len(self.errors) - 10} más")
        return "\n".join(lines)
