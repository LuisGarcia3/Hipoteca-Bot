"""Vectorized Monte Carlo scenarios. Hypothetical mathematics, not INVI terms."""
from dataclasses import dataclass
import numpy as np
import pandas as pd


@dataclass(frozen=True)
class Scenario:
    name: str
    months: int = 180
    annual_rate: float = .03
    discount: float = 0.0
    annual_indexation: float = 0.0


def payment(principal: float, rate: float, months: int) -> float:
    if principal < 0 or rate < 0 or months < 1:
        raise ValueError('Capital y tasa >=0; plazo >=1.')
    r = rate / 12
    return float(principal / months if r == 0 else principal * r / (1 - (1 + r) ** -months))


def monte_carlo(balance, income, scenario: Scenario, runs=2000, seed=2026,
                income_growth=.03, volatility=.10, shock_probability=.02,
                shock_severity=.30, baseline_missed=0):
    """Simulates income, ability to pay and balance. Three CONSECUTIVE misses marks distress.
    Assumptions: interest accrues when unpaid; payments never exceed due; indexation only adjusts scheduled
    installment annually, not principal. Rate is nominal fixed. No fees, taxes or legal rules.
    """
    if balance <= 0 or income <= 0 or runs < 100 or scenario.months < 1:
        raise ValueError('Saldo/ingreso positivos, simulaciones >=100 y meses >=1.')
    if not (0 <= scenario.discount < 1) or scenario.annual_rate < 0 or scenario.annual_indexation < 0:
        raise ValueError('Tasa, indexación y descuento deben ser válidos.')
    if volatility < 0 or not (0 <= shock_probability <= 1) or not (0 <= shock_severity < 1):
        raise ValueError('Parámetros de shocks inválidos.')
    rng = np.random.default_rng(seed)
    principal = balance * (1 - scenario.discount)
    due_base = payment(principal, scenario.annual_rate, scenario.months)
    balances = np.full(runs, principal, dtype=float)
    incomes = np.full(runs, income, dtype=float)
    total_paid = np.zeros(runs)
    longest_miss = np.zeros(runs, dtype=int)
    consecutive = np.full(runs, min(max(int(baseline_missed), 0), 2), dtype=int)
    ever_distressed = np.zeros(runs, dtype=bool)
    monthly_total = np.zeros(scenario.months)
    monthly_mean_income = np.zeros(scenario.months)
    monthly_distress = np.zeros(scenario.months)
    monthly_balance = np.zeros(scenario.months)
    for t in range(scenario.months):
        growth = (1 + income_growth) ** (1 / 12) - 1
        # Geometric shocks calibrated as approximately annualized volatility.
        incomes *= (1 + growth) * np.exp(rng.normal(-volatility**2 / 24, volatility / np.sqrt(12), runs))
        incomes *= np.where(rng.random(runs) < shock_probability, 1 - shock_severity, 1.)
        incomes = np.maximum(incomes, 1.)
        indexed_due = due_base * (1 + scenario.annual_indexation) ** (t // 12)
        owed = balances * (1 + scenario.annual_rate / 12)
        obligation = np.minimum(indexed_due, owed)
        burden = obligation / incomes
        # Stylized missed-payment model: burden drives failure, shocks are handled by lower income.
        miss_prob = np.clip(.015 + .90 * np.maximum(burden - .25, 0), .01, .90)
        miss = (rng.random(runs) < miss_prob) & (balances > .005)
        paid = np.where(miss, 0., obligation)
        balances = np.maximum(owed - paid, 0.)
        consecutive = np.where(miss, consecutive + 1, 0)
        longest_miss = np.maximum(longest_miss, consecutive)
        ever_distressed |= consecutive >= 3
        total_paid += paid
        monthly_total[t] = paid.mean()
        monthly_mean_income[t] = incomes.mean()
        monthly_distress[t] = ever_distressed.mean()
        monthly_balance[t] = balances.mean()
    end_balance = balances
    summary = {
        'mensualidad_inicial': due_base,
        'p_incumplimiento_3_consecutivos': float(ever_distressed.mean()),
        'p_saldo_pendiente_final': float((end_balance > 1).mean()),
        'pago_total_p50': float(np.quantile(total_paid, .50)),
        'pago_total_p90': float(np.quantile(total_paid, .90)),
        'saldo_final_p50': float(np.quantile(end_balance, .50)),
        'saldo_final_p90': float(np.quantile(end_balance, .90)),
        'recuperacion_media': float(total_paid.mean()),
    }
    trajectory = pd.DataFrame({
        'mes': np.arange(1, scenario.months + 1),
        'cobranza_media': monthly_total, 'ingreso_medio': monthly_mean_income,
        'proporcion_con_3_atrasos_consecutivos': monthly_distress,
        'saldo_medio': monthly_balance
    })
    details = pd.DataFrame({'pago_acumulado': total_paid, 'saldo_final': end_balance,
                            'tres_atrasos_consecutivos': ever_distressed.astype(int),
                            'max_atrasos_consecutivos': longest_miss})
    return summary, trajectory, details
