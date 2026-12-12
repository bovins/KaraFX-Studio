# Git 项目接续
该版本的独立提交历史位于交付的 KaraFX-Studio.bundle 内。压缩包没有工作区 .git 元数据。建议在空目录中从 bundle 克隆到新目录，保留本地提交与标签。

~~~powershell
git clone -b main .\KaraFX-Studio.bundle KaraFX-Source
Set-Location KaraFX-Source
git remote set-url origin https://github.com/bovins/KaraFX-Studio.git
git remote -v
git fetch origin
git branch -a
git log --oneline --graph --all
~~~

获取远端失败时先停止同步。仅当获取成功且确认目标仓库为空，执行以下命令。

~~~powershell
git push -u origin main
git push origin v0.2.0
~~~

若远端已有独立历史，先按远端默认分支创建集成分支并审阅差异，再选取本地提交。不要强推或自动覆盖远端。例如远端主分支确为 main 时，可先执行以下命令。

~~~powershell
git diff --stat origin/main main
git switch -c integrate/karafx-0.2 origin/main
git log --reverse --oneline main
~~~

按顺序选择需要的提交 cherry-pick，处理冲突、完成回归后再推集成分支。便携运行时和视频无需提交到 Git。
