"""
Medical Report Parser for the Medical RAG Assistant.
Extracts structured medical data from report text, identifies test values,
reference ranges, and flags abnormalities.
"""

import re
import logging
from typing import Optional
from datetime import datetime

logger = logging.getLogger(__name__)

# ─── Critical Thresholds for Emergency Flagging ───────────────────────────────
# Values that indicate potentially life-threatening conditions
CRITICAL_THRESHOLDS = {
    'hemoglobin': {'critical_low': 7.0, 'critical_high': 20.0, 'unit': 'g/dL'},
    'hgb': {'critical_low': 7.0, 'critical_high': 20.0, 'unit': 'g/dL'},
    'hb': {'critical_low': 7.0, 'critical_high': 20.0, 'unit': 'g/dL'},
    'glucose': {'critical_low': 40.0, 'critical_high': 500.0, 'unit': 'mg/dL'},
    'blood glucose': {'critical_low': 40.0, 'critical_high': 500.0, 'unit': 'mg/dL'},
    'fasting glucose': {'critical_low': 40.0, 'critical_high': 500.0, 'unit': 'mg/dL'},
    'potassium': {'critical_low': 2.5, 'critical_high': 6.5, 'unit': 'mEq/L'},
    'sodium': {'critical_low': 120.0, 'critical_high': 160.0, 'unit': 'mEq/L'},
    'calcium': {'critical_low': 6.0, 'critical_high': 13.0, 'unit': 'mg/dL'},
    'platelets': {'critical_low': 50.0, 'critical_high': 1000.0, 'unit': 'x10³/µL'},
    'platelet count': {'critical_low': 50.0, 'critical_high': 1000.0, 'unit': 'x10³/µL'},
    'wbc': {'critical_low': 2.0, 'critical_high': 30.0, 'unit': 'x10³/µL'},
    'white blood cells': {'critical_low': 2.0, 'critical_high': 30.0, 'unit': 'x10³/µL'},
    'creatinine': {'critical_low': None, 'critical_high': 10.0, 'unit': 'mg/dL'},
    'inr': {'critical_low': None, 'critical_high': 5.0, 'unit': ''},
    'troponin': {'critical_low': None, 'critical_high': 0.4, 'unit': 'ng/mL'},
}

# ─── Report Type Classification Keywords ─────────────────────────────────────
REPORT_TYPE_KEYWORDS = {
    'blood_test': [
        'complete blood count', 'cbc', 'hemoglobin', 'hematocrit', 'wbc', 'rbc',
        'platelet', 'blood test', 'hematology', 'blood work', 'blood panel'
    ],
    'metabolic_panel': [
        'metabolic panel', 'bmp', 'cmp', 'glucose', 'creatinine', 'bun',
        'electrolytes', 'sodium', 'potassium', 'calcium', 'chloride', 'bicarbonate'
    ],
    'lipid_panel': [
        'lipid', 'cholesterol', 'triglyceride', 'hdl', 'ldl', 'vldl',
        'lipid profile', 'lipid panel'
    ],
    'liver_panel': [
        'liver function', 'lft', 'ast', 'alt', 'bilirubin', 'albumin',
        'alkaline phosphatase', 'hepatic', 'sgot', 'sgpt'
    ],
    'thyroid_panel': [
        'thyroid', 'tsh', 't3', 't4', 'free t3', 'free t4', 'thyroid function'
    ],
    'kidney_panel': [
        'kidney', 'renal', 'gfr', 'egfr', 'creatinine clearance', 'urea',
        'bun', 'uric acid'
    ],
    'mri': [
        'mri', 'magnetic resonance', 'mr imaging', 'mri scan', 'impression',
        'findings', 'contrast'
    ],
    'ct_scan': [
        'ct scan', 'computed tomography', 'cat scan', 'ct with contrast',
        'ct without contrast'
    ],
    'xray': [
        'x-ray', 'xray', 'radiograph', 'chest x-ray', 'chest xray', 'pa view'
    ],
    'prescription': [
        'prescription', 'rx', 'medication', 'dosage', 'tablet', 'capsule',
        'mg daily', 'twice daily', 'prescribed'
    ],
    'discharge_summary': [
        'discharge summary', 'discharge', 'admitted', 'discharged',
        'hospital stay', 'admission', 'chief complaint'
    ],
    'pathology': [
        'pathology', 'biopsy', 'histopathology', 'cytology', 'specimen',
        'microscopic', 'gross examination'
    ],
    'urinalysis': [
        'urinalysis', 'urine test', 'urine analysis', 'urine routine',
        'specific gravity', 'ph urine'
    ]
}

# ─── Common Lab Test Patterns ─────────────────────────────────────────────────
# Format: test_name regex, value capture, unit capture, range capture
LAB_TEST_PATTERNS = [
    # Pattern 1: "Test Name: 12.5 g/dL (12.0 - 17.5)" or "Test Name  12.5  g/dL  12.0-17.5"
    re.compile(
        r'(?P<name>[A-Za-z][A-Za-z\s\(\)\/\-\.]+?)\s*[:\|\t]\s*'
        r'(?P<value>\d+\.?\d*)\s*'
        r'(?P<unit>[A-Za-z%µ\/³\.\-]+(?:\s*\/\s*[A-Za-z%µ\/³\.\-]+)?)\s*'
        r'[\(\[\|]?\s*(?P<range_low>\d+\.?\d*)\s*[-–—to]\s*(?P<range_high>\d+\.?\d*)\s*[\)\]\|]?',
        re.IGNORECASE
    ),
    # Pattern 2: "Test Name    Value    Unit    Low - High"  (tab/space separated)
    re.compile(
        r'(?P<name>[A-Za-z][A-Za-z\s\(\)\/\-\.]+?)\s{2,}'
        r'(?P<value>\d+\.?\d*)\s{1,}'
        r'(?P<unit>[A-Za-z%µ\/³\.\-]+(?:\s*\/\s*[A-Za-z%µ\/³\.\-]+)?)\s{1,}'
        r'(?P<range_low>\d+\.?\d*)\s*[-–—]\s*(?P<range_high>\d+\.?\d*)',
        re.IGNORECASE
    ),
    # Pattern 3: "Test Name: Value Unit (Ref: Low - High)" 
    re.compile(
        r'(?P<name>[A-Za-z][A-Za-z\s\(\)\/\-\.]+?)\s*[:\|]\s*'
        r'(?P<value>\d+\.?\d*)\s*'
        r'(?P<unit>[A-Za-z%µ\/³\.\-]+(?:\s*\/\s*[A-Za-z%µ\/³\.\-]+)?)\s*'
        r'[\(\[]?\s*(?:Ref|Reference|Normal|Range)?[:\s]*'
        r'(?P<range_low>\d+\.?\d*)\s*[-–—to]\s*(?P<range_high>\d+\.?\d*)\s*[\)\]]?',
        re.IGNORECASE
    ),
]

# Simpler pattern for when we can't parse ranges
SIMPLE_TEST_PATTERN = re.compile(
    r'(?P<name>[A-Za-z][A-Za-z\s\(\)\/\-\.]{2,30}?)\s*[:\|\t]\s*'
    r'(?P<value>\d+\.?\d*)\s*'
    r'(?P<unit>[A-Za-z%µ\/³\.\-]+(?:\s*\/\s*[A-Za-z%µ\/³\.\-]+)?)',
    re.IGNORECASE
)


def classify_report_type(text: str) -> str:
    """
    Classify a medical report into a category based on its content.
    
    Args:
        text: Full text of the medical report.
        
    Returns:
        Report type string (e.g., 'blood_test', 'mri', 'prescription').
    """
    text_lower = text.lower()
    scores = {}
    
    for report_type, keywords in REPORT_TYPE_KEYWORDS.items():
        score = sum(1 for kw in keywords if kw in text_lower)
        if score > 0:
            scores[report_type] = score
    
    if scores:
        return max(scores, key=scores.get)
    return 'unknown'


def extract_date(text: str) -> Optional[str]:
    """
    Extract date from medical report text.
    
    Tries multiple common date formats.
    
    Returns:
        Date string in YYYY-MM-DD format, or None.
    """
    date_patterns = [
        # MM/DD/YYYY or MM-DD-YYYY
        r'(?:Date|Report Date|Collection Date|Test Date)[:\s]*(\d{1,2})[/\-](\d{1,2})[/\-](\d{4})',
        # DD-Mon-YYYY (e.g., 15-Jan-2024)
        r'(?:Date|Report Date|Collection Date|Test Date)[:\s]*(\d{1,2})[/\-]([A-Za-z]{3,9})[/\-](\d{4})',
        # YYYY-MM-DD
        r'(?:Date|Report Date|Collection Date|Test Date)[:\s]*(\d{4})[/\-](\d{1,2})[/\-](\d{1,2})',
        # Standalone date patterns
        r'(\d{1,2})[/\-](\d{1,2})[/\-](\d{4})',
        r'(\d{4})[/\-](\d{1,2})[/\-](\d{1,2})',
    ]
    
    for pattern in date_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            groups = match.groups()
            try:
                # Try parsing various formats
                for fmt in ['%m/%d/%Y', '%d/%m/%Y', '%Y-%m-%d', '%d-%b-%Y', '%m-%d-%Y']:
                    try:
                        date_str = '/'.join(groups)
                        parsed = datetime.strptime(date_str, fmt.replace('-', '/'))
                        return parsed.strftime('%Y-%m-%d')
                    except (ValueError, TypeError):
                        continue
                
                # If groups look like YYYY, MM, DD
                if len(groups[0]) == 4:
                    return f"{groups[0]}-{groups[1].zfill(2)}-{groups[2].zfill(2)}"
                elif len(groups[2]) == 4:
                    return f"{groups[2]}-{groups[0].zfill(2)}-{groups[1].zfill(2)}"
            except Exception:
                continue
    
    return None


def extract_patient_id(text: str) -> Optional[str]:
    """
    Extract patient ID from medical report text.
    
    Returns:
        Patient ID string, or None.
    """
    patterns = [
        r'(?:Patient\s*ID|Patient\s*No|MRN|Medical\s*Record\s*Number|ID)[:\s#]*([A-Za-z0-9\-]+)',
        r'(?:PID|Pat\.\s*ID)[:\s#]*([A-Za-z0-9\-]+)',
    ]
    
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return match.group(1).strip()
    
    return None


def determine_status(value: float, range_low: Optional[float], range_high: Optional[float], test_name: str) -> dict:
    """
    Determine the status of a test value compared to its reference range.
    
    Returns:
        Dict with 'status' and 'is_critical' keys.
    """
    status = 'NORMAL'
    is_critical = False
    
    if range_low is not None and range_high is not None:
        if value < range_low:
            status = 'LOW'
        elif value > range_high:
            status = 'HIGH'
    
    # Check critical thresholds
    test_key = test_name.lower().strip()
    if test_key in CRITICAL_THRESHOLDS:
        thresholds = CRITICAL_THRESHOLDS[test_key]
        if thresholds['critical_low'] is not None and value < thresholds['critical_low']:
            status = 'CRITICAL_LOW'
            is_critical = True
        if thresholds['critical_high'] is not None and value > thresholds['critical_high']:
            status = 'CRITICAL_HIGH'
            is_critical = True
    
    return {'status': status, 'is_critical': is_critical}


def extract_lab_tests(text: str) -> list:
    """
    Extract structured lab test data from report text.
    
    Uses multiple regex patterns to handle different report formats.
    
    Returns:
        List of dicts, each with: name, value, unit, range_low, range_high, status, is_critical
    """
    tests = []
    seen_names = set()
    
    # Try structured patterns first (with ranges)
    for pattern in LAB_TEST_PATTERNS:
        for match in pattern.finditer(text):
            name = match.group('name').strip().rstrip(':|-')
            # If name contains newlines, take only the last line (the actual test name)
            if '\n' in name:
                name = name.split('\n')[-1].strip().rstrip(':|-')
            # Remove leading dashes/equals
            name = name.lstrip('-=').strip()
            # Skip very short, too long, or obviously non-test names
            skip_words = ['the', 'and', 'for', 'test', 'result', 'value', 'unit', 'range', 'normal', 'reference', 'interpretation', 'note']
            if len(name) < 2 or len(name) > 40 or name.lower() in skip_words:
                continue
            # Skip if name looks like a section header (all caps with special chars)
            if name.count('-') > 3 or name.count('=') > 1:
                continue
            
            name_key = name.lower()
            if name_key in seen_names:
                continue
            seen_names.add(name_key)
            
            try:
                value = float(match.group('value'))
                unit = match.group('unit').strip()
                range_low = float(match.group('range_low'))
                range_high = float(match.group('range_high'))
                
                # Sanity check: range_low should be less than range_high
                if range_low > range_high:
                    range_low, range_high = range_high, range_low
                
                status_info = determine_status(value, range_low, range_high, name)
                
                tests.append({
                    'name': name,
                    'value': value,
                    'unit': unit,
                    'range_low': range_low,
                    'range_high': range_high,
                    'status': status_info['status'],
                    'is_critical': status_info['is_critical']
                })
            except (ValueError, TypeError):
                continue
    
    # If we didn't find many tests with ranges, try simple pattern
    if len(tests) < 3:
        for match in SIMPLE_TEST_PATTERN.finditer(text):
            name = match.group('name').strip().rstrip(':|-')
            if len(name) < 2:
                continue
            
            name_key = name.lower()
            if name_key in seen_names:
                continue
            seen_names.add(name_key)
            
            try:
                value = float(match.group('value'))
                unit = match.group('unit').strip()
                
                status_info = determine_status(value, None, None, name)
                
                tests.append({
                    'name': name,
                    'value': value,
                    'unit': unit,
                    'range_low': None,
                    'range_high': None,
                    'status': status_info['status'],
                    'is_critical': status_info['is_critical']
                })
            except (ValueError, TypeError):
                continue
    
    return tests


def parse_medical_report(text: str, filename: str = "") -> dict:
    """
    Full medical report parsing pipeline.
    
    Extracts structured data from raw report text including:
    - Report type classification
    - Date and patient ID extraction
    - Lab test values with status indicators
    - Critical value detection
    
    Args:
        text: Full text of the medical report.
        filename: Original filename for context.
        
    Returns:
        Structured report dict with all extracted data.
    """
    report_type = classify_report_type(text)
    date = extract_date(text)
    patient_id = extract_patient_id(text)
    tests = extract_lab_tests(text)
    
    has_critical = any(t['is_critical'] for t in tests)
    abnormal_tests = [t for t in tests if t['status'] != 'NORMAL']
    
    return {
        'report_type': report_type,
        'report_type_label': report_type.replace('_', ' ').title(),
        'date': date,
        'patient_id': patient_id,
        'filename': filename,
        'tests': tests,
        'total_tests': len(tests),
        'abnormal_count': len(abnormal_tests),
        'has_critical_values': has_critical,
        'critical_tests': [t for t in tests if t['is_critical']],
        'raw_text': text[:5000],  # Store first 5000 chars for reference
    }


def format_tests_for_context(tests: list) -> str:
    """
    Format extracted test data into a readable string for RAG context injection.
    
    Args:
        tests: List of parsed test dicts.
        
    Returns:
        Formatted string with test results and status.
    """
    if not tests:
        return ""
    
    lines = ["Structured Test Results:"]
    lines.append("-" * 70)
    lines.append(f"{'Test Name':<25} {'Value':<12} {'Unit':<12} {'Range':<15} {'Status':<10}")
    lines.append("-" * 70)
    
    for t in tests:
        range_str = f"{t['range_low']}-{t['range_high']}" if t['range_low'] is not None else "N/A"
        status_marker = ""
        if t['status'] == 'HIGH':
            status_marker = "↑ HIGH"
        elif t['status'] == 'LOW':
            status_marker = "↓ LOW"
        elif t['status'] == 'CRITICAL_HIGH':
            status_marker = "⚠️ CRITICAL HIGH"
        elif t['status'] == 'CRITICAL_LOW':
            status_marker = "⚠️ CRITICAL LOW"
        else:
            status_marker = "✓ Normal"
        
        lines.append(f"{t['name']:<25} {t['value']:<12} {t['unit']:<12} {range_str:<15} {status_marker}")
    
    lines.append("-" * 70)
    return "\n".join(lines)
