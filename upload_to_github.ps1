#!/usr/bin/env powershell
# RMAB 项目上传脚本

Write-Host "============================================" -ForegroundColor Green
Write-Host "  RMAB 项目上传到 GitHub" -ForegroundColor Green
Write-Host "============================================" -ForegroundColor Green
Write-Host ""

# 设置变量
$repoUrl = "https://github.com/ZZY-0813/RMAB.git"
$projectDir = "C:\RMAB"

# 检查是否在正确目录
if ((Get-Location).Path -ne $projectDir) {
    Write-Host "切换到项目目录: $projectDir" -ForegroundColor Yellow
    Set-Location $projectDir
}

Write-Host "当前目录: $(Get-Location)" -ForegroundColor Cyan
Write-Host ""

# 步骤 1: 初始化 git
Write-Host "步骤 1: 初始化 Git 仓库..." -ForegroundColor Yellow
if (Test-Path ".git") {
    Write-Host "  Git 仓库已存在，跳过初始化" -ForegroundColor Gray
} else {
    git init
    Write-Host "  Git 仓库初始化完成" -ForegroundColor Green
}
Write-Host ""

# 步骤 2: 配置 git（使用默认配置）
Write-Host "步骤 2: 配置 Git 用户信息..." -ForegroundColor Yellow
$gitName = git config user.name
$gitEmail = git config user.email

if (-not $gitName) {
    git config user.name "ZZY-0813"
    Write-Host "  设置用户名: ZZY-0813" -ForegroundColor Gray
}
if (-not $gitEmail) {
    git config user.email "user@example.com"
    Write-Host "  设置邮箱: user@example.com" -ForegroundColor Gray
}
Write-Host "  当前用户: $(git config user.name)" -ForegroundColor Gray
Write-Host ""

# 步骤 3: 创建 .gitignore
Write-Host "步骤 3: 创建 .gitignore 文件..." -ForegroundColor Yellow
$gitignoreContent = @"
# Python
__pycache__/
*.py[cod]
*$py.class
*.so
.Python
build/
develop-eggs/
dist/
downloads/
eggs/
.eggs/
lib/
lib64/
parts/
sdist/
var/
wheels/
*.egg-info/
.installed.cfg
*.egg

# Virtual environments
venv/
ENV/
env/
.venv

# IDE
.vscode/
.idea/
*.swp
*.swo
*~

# ChromaDB (大文件，不需要上传)
chroma_db/

# Environment variables
.env
.env.local

# Logs
*.log
logs/

# OS
.DS_Store
Thumbs.db

# Test files
test_*.py
*_test.py
"@

Set-Content -Path ".gitignore" -Value $gitignoreContent -Encoding UTF8
Write-Host "  .gitignore 创建完成" -ForegroundColor Green
Write-Host ""

# 步骤 4: 添加远程仓库
Write-Host "步骤 4: 配置远程仓库..." -ForegroundColor Yellow
$remote = git remote get-url origin 2>$null
if ($remote) {
    Write-Host "  远程仓库已存在: $remote" -ForegroundColor Gray
    if ($remote -ne $repoUrl) {
        git remote set-url origin $repoUrl
        Write-Host "  更新远程仓库地址" -ForegroundColor Gray
    }
} else {
    git remote add origin $repoUrl
    Write-Host "  添加远程仓库: $repoUrl" -ForegroundColor Green
}
Write-Host ""

# 步骤 5: 添加文件
Write-Host "步骤 5: 添加文件到暂存区..." -ForegroundColor Yellow
git add .
Write-Host "  文件已添加" -ForegroundColor Green
Write-Host ""

# 步骤 6: 检查状态
Write-Host "步骤 6: 检查 Git 状态..." -ForegroundColor Yellow
git status
Write-Host ""

# 步骤 7: 提交
Write-Host "步骤 7: 提交代码..." -ForegroundColor Yellow
$commitMessage = "Initial commit: RMAB framework with UCR support`n`n- Add multi-agent system (Requirement, Retrieval, CodeGen, Verification)`n- Integrate ChromaDB for vector retrieval`n- Support UCR DAG format generation`n- Add 34 UCR protocols knowledge base"

git commit -m $commitMessage
Write-Host "  代码提交完成" -ForegroundColor Green
Write-Host ""

# 步骤 8: 推送
Write-Host "步骤 8: 推送到 GitHub..." -ForegroundColor Yellow
Write-Host "  如果提示输入密码，请使用 GitHub Personal Access Token" -ForegroundColor Cyan
Write-Host "  获取方式: https://github.com/settings/tokens" -ForegroundColor Cyan
Write-Host ""

git branch -M main
$pushResult = git push -u origin main 2>&1

if ($LASTEXITCODE -eq 0) {
    Write-Host ""
    Write-Host "============================================" -ForegroundColor Green
    Write-Host "  上传成功!" -ForegroundColor Green
    Write-Host "============================================" -ForegroundColor Green
    Write-Host ""
    Write-Host "仓库地址: https://github.com/ZZY-0813/RMAB" -ForegroundColor Cyan
    Write-Host ""
} else {
    Write-Host ""
    Write-Host "============================================" -ForegroundColor Red
    Write-Host "  上传失败，尝试解决..." -ForegroundColor Red
    Write-Host "============================================" -ForegroundColor Red
    Write-Host ""
    
    # 尝试拉取并合并
    Write-Host "尝试拉取远程更改并合并..." -ForegroundColor Yellow
    git pull origin main --rebase
    
    if ($LASTEXITCODE -eq 0) {
        Write-Host "再次推送..." -ForegroundColor Yellow
        git push -u origin main
    } else {
        Write-Host "需要手动解决冲突，请运行: git status" -ForegroundColor Red
    }
}

Write-Host ""
Write-Host "按任意键退出..." -ForegroundColor Gray
$null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")
