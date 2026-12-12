# Git 接续

主仓库为 [bovins/KaraFX-Studio](https://github.com/bovins/KaraFX-Studio)，默认分支为 main。首次集成以 GitHub 初始提交 c03b09e 为第一父历史，保留 Apache 2.0 许可证，合并本地开发记录。v0.1.0 和 v0.2.0 沿用原标签，Windows PySide6 实测脚本及本次集成位于后续提交中。

~~~powershell
git clone https://github.com/bovins/KaraFX-Studio.git
cd KaraFX-Studio
git log --oneline --graph --decorate --all
git tag -n
~~~

已有本地仓库时先执行 git fetch origin --tags 和 git status -sb。确认无本地修改且分支可以快进后，用 git merge --ff-only origin/main 更新。若有分叉，先比较历史并在独立分支集成。不要强推，不要移动已发布的标签。

旧便携包内的 bundle 只包含当时的本地历史。若从其克隆，先检查 git remote -v，将指向该 bundle 的 origin 改成上述 HTTPS 地址，再获取远端。个人字幕、视频、依赖包和虚拟环境不要纳入版本控制。
