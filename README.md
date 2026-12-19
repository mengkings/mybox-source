# mybox 自用源（单仓多站）

孟伟自用点播源：整合肥猫、王二小、老刘备、小马、小盒子、刺桐等长期维护上游，
去重验活后生成一份单仓多站配置，直播段为自有 live-tv 聚合。

- 主地址：https://cdn.jsdelivr.net/gh/mengkings/mybox-source@main/config.json
- 备用：https://raw.githubusercontent.com/mengkings/mybox-source/main/config.json
- 自动更新：GitHub Actions 每 12 小时重拉上游、验活采集站，失效清除、新站同步，地址不变。
- 状态见 status.json。仅供个人使用，站点版权归原作者。
- 注：饭太硬接口有软件包名白名单校验，mybox 非白名单慎填，本配置未收录。
