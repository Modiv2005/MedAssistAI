"""
Report Analyzer for the Medical RAG Assistant.
Provides multi-report comparison, trend analysis, auto-summarization,
and emergency value detection.
"""

import os
import logging
from typing import Optional
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)
LLM_MODEL = os.getenv('LLM_MODEL', 'gpt-3.5-turbo')


def compare_reports(reports: list) -> dict:
    """Compare test values across multiple reports side-by-side."""
    if len(reports) < 2:
        return {'error': 'At least 2 reports needed.', 'comparisons': []}
    all_test_names = set()
    for report in reports:
        for test in report.get('tests', []):
            all_test_names.add(test['name'].lower())
    comparisons = []
    for test_name in sorted(all_test_names):
        row = {'test_name': test_name.title(), 'values': []}
        prev_value = None
        for report in reports:
            matching = None
            for test in report.get('tests', []):
                if test['name'].lower() == test_name:
                    matching = test
                    break
            if matching:
                delta = round(matching['value'] - prev_value, 2) if prev_value is not None else None
                direction = ('↑' if delta > 0 else ('↓' if delta < 0 else '→')) if delta is not None else '—'
                entry = {
                    'report_id': report['report_id'], 'date': report.get('date', 'N/A'),
                    'filename': report['filename'], 'value': matching['value'],
                    'unit': matching['unit'], 'status': matching['status'],
                    'range_low': matching.get('range_low'), 'range_high': matching.get('range_high'),
                    'delta': delta, 'direction': direction,
                }
                prev_value = matching['value']
            else:
                entry = {
                    'report_id': report['report_id'], 'date': report.get('date', 'N/A'),
                    'filename': report['filename'], 'value': None, 'unit': None,
                    'status': 'N/A', 'delta': None, 'direction': '—',
                }
                prev_value = None
            row['values'].append(entry)
        comparisons.append(row)
    return {
        'report_count': len(reports),
        'reports': [{'report_id': r['report_id'], 'filename': r['filename'],
                     'date': r.get('date', 'N/A'), 'report_type': r.get('report_type_label', 'Unknown')} for r in reports],
        'comparisons': comparisons,
    }


def analyze_trends(test_name: str, reports: list) -> dict:
    """Analyze the trend of a specific test value across multiple reports."""
    data_points = []
    for report in reports:
        for test in report.get('tests', []):
            if test['name'].lower() == test_name.lower():
                data_points.append({
                    'report_id': report['report_id'], 'date': report.get('date', 'Unknown'),
                    'filename': report['filename'], 'value': test['value'], 'unit': test['unit'],
                    'status': test['status'], 'range_low': test.get('range_low'), 'range_high': test.get('range_high'),
                })
                break
    if len(data_points) < 2:
        return {'test_name': test_name, 'data_points': data_points, 'trend': 'insufficient_data',
                'message': f"Need at least 2 reports with {test_name} values for trend analysis."}
    values = [dp['value'] for dp in data_points]
    first, last = values[0], values[-1]
    overall_trend = 'increasing' if last > first * 1.05 else ('decreasing' if last < first * 0.95 else 'stable')
    trend_quality = 'neutral'
    range_low = data_points[0].get('range_low')
    range_high = data_points[0].get('range_high')
    if range_low is not None and range_high is not None:
        mid = (range_low + range_high) / 2
        trend_quality = 'improving' if abs(last - mid) < abs(first - mid) else ('worsening' if abs(last - mid) > abs(first - mid) else 'neutral')
    return {
        'test_name': test_name, 'data_points': data_points, 'trend': overall_trend,
        'trend_quality': trend_quality, 'change': round(last - first, 2),
        'change_percent': round(((last - first) / first) * 100, 1) if first != 0 else 0,
        'reference_range': {'low': range_low, 'high': range_high} if range_low is not None else None,
    }


def auto_summarize(report: dict) -> str:
    """Generate a plain-English summary of a medical report."""
    openai_key = os.getenv('OPENAI_API_KEY')
    if not openai_key:
        return _generate_local_summary(report)
    client = OpenAI(api_key=openai_key)
    test_lines = []
    for test in report.get('tests', []):
        rng = f"(Normal: {test['range_low']}-{test['range_high']})" if test.get('range_low') is not None else ""
        test_lines.append(f"- {test['name']}: {test['value']} {test['unit']} {rng} — {test['status']}")
    test_summary = "\n".join(test_lines) if test_lines else "No structured test data."
    prompt = f"""Summarize this medical report simply. Do NOT give medical advice. Highlight abnormal values.
Report Type: {report.get('report_type_label', 'Medical Report')}
Date: {report.get('date', 'Not specified')}
Tests: {report.get('total_tests', 0)}, Abnormal: {report.get('abnormal_count', 0)}
Results:\n{test_summary}\nSummary:"""
    try:
        response = client.chat.completions.create(
            model=LLM_MODEL,
            messages=[{"role": "system", "content": "You are a medical report summarizer. Explain simply. Never give advice."},
                      {"role": "user", "content": prompt}],
            temperature=0.0, max_tokens=500)
        return response.choices[0].message.content
    except Exception as e:
        logger.error(f"LLM summarization error: {e}")
        return _generate_local_summary(report)


def _generate_local_summary(report: dict) -> str:
    """Generate a basic summary without LLM (fallback)."""
    lines = [f"Report Type: {report.get('report_type_label', 'Medical Report')}"]
    if report.get('date'):
        lines.append(f"Date: {report['date']}")
    total = report.get('total_tests', 0)
    abnormal = report.get('abnormal_count', 0)
    if total > 0:
        lines.append(f"Total tests: {total}")
        if abnormal > 0:
            lines.append(f"Abnormal results: {abnormal}")
            for test in report.get('tests', []):
                if test['status'] != 'NORMAL':
                    rng = f"(Normal: {test['range_low']}-{test['range_high']})" if test.get('range_low') is not None else ""
                    lines.append(f"  • {test['name']}: {test['value']} {test['unit']} — {test['status']} {rng}")
        else:
            lines.append("All values within normal ranges.")
    if report.get('has_critical_values'):
        lines.append("\n⚠️ CRITICAL VALUES — Consult healthcare provider immediately.")
    return "\n".join(lines)


def get_emergency_flags(report: dict) -> list:
    """Check a report for critical/emergency values."""
    flags = []
    for test in report.get('tests', []):
        if test.get('is_critical'):
            severity = 'dangerously low' if 'LOW' in test['status'] else 'dangerously high'
            flags.append({
                'test_name': test['name'], 'value': test['value'], 'unit': test['unit'],
                'status': test['status'],
                'message': f"CRITICAL: {test['name']} is {test['value']} {test['unit']} — {severity}. Consult healthcare provider immediately.",
            })
    return flags
