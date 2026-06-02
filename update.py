#!/usr/bin/env python3
"""
AI+内容 赛道图谱 · 自动更新脚本
================================
功能：
  1. 验证所有已收录项目的 URL 可达性
  2. 更新 index.html 中的 URL 状态标记
  3. 将更新提交到 GitHub 并自动部署

扩展方式（后续可接入）：
  · 添加新的数据源（观猹 API/爬虫、量子位 RSS 等）
  · 对接 AI 自动提取项目结构化信息
  · 人工审核后合并到主数据

当前版本：v1.0 — URL 健康检查 + 自动提交
"""

import subprocess, json, re, os, sys
from datetime import datetime

REPO_DIR = "/Users/bytedance/ai-content-map"
HTML_FILE = f"{REPO_DIR}/index.html"

def run(cmd, timeout=15):
    """Run shell command, return stdout"""
    try:
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout)
        return r.stdout.strip()
    except:
        return ""

def check_url(url, timeout=10):
    """Check if a URL is reachable. Return HTTP code or 'DOWN'."""
    try:
        result = run(f"curl -s -o /dev/null -w '%{{http_code}}' --max-time {timeout} -L '{url}'", timeout+3)
        code = result.strip()
        if code and code.isdigit() and code != '000':
            return int(code)
        return None
    except:
        return None

def extract_urls_from_html():
    """Extract all project URLs from the data layer in index.html"""
    with open(HTML_FILE, 'r') as f:
        html = f.read()
    
    # Find all url entries in the data: url:"xxx",ok:true/false
    pattern = r'url:"([^"]+)",ok:(![01])'
    matches = re.findall(pattern, html)
    
    results = []
    for url, ok_str in matches:
        results.append({
            'url': url,
            'old_ok': ok_str == '!0'  # !0 = true, !1 = false
        })
    return results

def update_html_status(results):
    """Update ok: flags in index.html based on check results"""
    with open(HTML_FILE, 'r') as f:
        html = f.read()
    
    updated = 0
    for r in results:
        old_flag = '!0' if r['old_ok'] else '!1'
        new_flag = '!0' if r['new_ok'] else '!1'
        if old_flag != new_flag:
            # Replace the specific occurrence
            pattern = f'url:"{re.escape(r["url"])}",ok:{old_flag}'
            replacement = f'url:"{re.escape(r["url"])}",ok:{new_flag}'
            html = html.replace(pattern, replacement)
            updated += 1
    
    if updated > 0:
        with open(HTML_FILE, 'w') as f:
            f.write(html)
    
    return updated

def git_commit_and_push():
    """Commit changes and push to GitHub"""
    os.chdir(REPO_DIR)
    
    # Pull latest first
    run("git pull origin main --rebase")
    
    # Check for changes
    status = run("git status --porcelain")
    if not status:
        print("  No changes to commit.")
        return False
    
    # Stage and commit
    run('git add index.html')
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    run(f'git commit -m "Auto-update: URL health check [{timestamp}]"')
    
    # Push
    result = run("git push origin main")
    print(f"  Push result: {result[:100] if result else 'OK'}")
    return True

def main():
    print("=" * 60)
    print(f"AI+Content Map · Auto Updater")
    print(f"Run time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)
    
    # Step 1: Parse current data
    print("\n[1/3] Extracting URLs from index.html...")
    entries = extract_urls_from_html()
    print(f"  Found {len(entries)} URL entries")
    
    # Step 2: Check URLs (sample mode for speed, full mode on weekends)
    is_weekend = datetime.now().weekday() >= 5
    sample_size = len(entries) if is_weekend else min(15, len(entries))
    
    print(f"\n[2/3] Checking URLs (mode: {'full' if is_weekend else 'sample ' + str(sample_size)})...")
    
    import random
    to_check = random.sample(entries, sample_size) if sample_size < len(entries) else entries
    
    changed = 0
    for i, entry in enumerate(to_check):
        new_ok = check_url(entry['url'])
        entry['new_ok'] = new_ok is not None and 200 <= new_ok < 500
        entry['http_code'] = new_ok
        
        status_icon = '🟢' if entry['new_ok'] else '🔴'
        changed_mark = ' [CHANGED]' if entry['new_ok'] != entry['old_ok'] else ''
        if entry['new_ok'] != entry['old_ok']:
            changed += 1
        print(f"  {i+1:>3}. {status_icon} {entry['url'][:45]:<45} HTTP {entry['http_code']}{changed_mark}")
    
    # For unchecked entries, keep old status
    for entry in entries:
        if 'new_ok' not in entry:
            entry['new_ok'] = entry['old_ok']
    
    print(f"\n  Changes detected: {changed}")
    
    # Step 3: Update and push
    if changed > 0 or is_weekend:
        print("\n[3/3] Updating index.html and pushing...")
        updates = update_html_status(entries)
        print(f"  URL status updates: {updates}")
        
        if git_commit_and_push():
            print("  ✓ Deployed! https://biancabian77.github.io/ai-content-map/")
    else:
        print("\n[3/3] No changes. Skipping commit.")
    
    print("\nDone.")

if __name__ == '__main__':
    main()
