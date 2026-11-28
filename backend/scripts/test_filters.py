import urllib.request
import json

def run_filter_check(url, label):
    try:
        req = urllib.request.urlopen(url)
        data = json.loads(req.read().decode())
        items = data.get('items', [])
        total = data.get('total', 0)
        print(f"[{label}]: OK (count={len(items)}, total={total})")
        if items:
            first = items[0]
            print(f"   -> [{first.get('company')}] {first.get('title')} | Region: {first.get('region')} | Level: {first.get('level')} | Stipend: {first.get('stipend_or_salary')}")
    except Exception as e:
        print(f"[{label}]: FAILED -> {e}")

base = "http://127.0.0.1:8000/api/jobs"

print("--- Testing All Filter Combinations ---")
run_filter_check(base, "1. All Jobs")
run_filter_check(f"{base}?region=india", "2. Region: India")
run_filter_check(f"{base}?region=remote_global", "3. Region: Remote / Global")
run_filter_check(f"{base}?level=intern", "4. Level: Intern")
run_filter_check(f"{base}?level=fresher", "5. Level: Fresher")
run_filter_check(f"{base}?q=development", "6. Search: 'development'")
run_filter_check(f"{base}?q=python", "7. Search: 'python'")
run_filter_check(f"{base}?q=AI", "8. Search: 'AI'")
run_filter_check(f"{base}?track=frontend", "9. Track: Frontend")
run_filter_check(f"{base}?track=backend", "10. Track: Backend")
run_filter_check(f"{base}?track=ai-ml", "11. Track: AI/ML")
run_filter_check(f"{base}?has_stipend=true", "12. Has Stipend")
run_filter_check(f"{base}?has_contact=true", "13. Has Contact")
run_filter_check(f"{base}?sort_by=recent", "14. Sort: Recent")
run_filter_check(f"{base}?sort_by=relevance", "15. Sort: Relevance")
run_filter_check(f"{base}?region=india&level=intern&track=backend", "16. Combined: India + Intern + Backend")
