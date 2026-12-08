# cuk-wifi-ha

[![View in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=htx996&repository=cuk-wifi-ha&category=integration)
[![Add to Home Assistant](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start?domain=cuk_wifi_ha)

`cuk-wifi-ha` 是一个 Home Assistant 自定义集成，用来解码 `ha_xiaomi_home` 暴露出的酷态科端口原始 `uint32` 数值，并生成可直接使用的电压、电流、功率、协议和端口占用状态实体。

## 适用范围

本项目当前只适用于以下组合场景：

- 充电器型号：`CUKTECH TA1208`
- 显示屏型号：`AP01 万象屏`
- 接入方式：通过小米官方 `Xiaomi Home` / `ha_xiaomi_home` 集成接入 Home Assistant
- 数据来源：Xiaomi Home 已经在 HA 中暴露出各端口的原始数值传感器

如果你的设备型号、固件、配件组合或上游实体命名方式不同，本项目不保证可用。

## 项目目标

- 复用官方小米 Home Assistant 集成已经拿到的 Wi-Fi 数据
- 不修改 `ha_xiaomi_home` 源码
- 将原始十进制 `uint32` 数值解码为可读实体
- 在 HA 中生成一个新的虚拟设备来承载派生实体

## 解码规则（v0.3.0）

根据 AP01 米家插件 1.1.16 的主页面解码逻辑，端口信息为 4 字节 uint32，b0 为最低字节：

| 字节 | 含义 |
| --- | --- |
| b0 | 低 7 位为状态；最高位为电压的第 9 位 |
| b1 | 原始端口编码，尚无可靠名称映射 |
| b2 | 电流，单位 0.1 A |
| b3 | 电压低 8 位，单位 0.1 V |

电压 = (b3 | ((b0 >> 7) << 8)) / 10，电流 = b2 / 10，功率 = 电压 × 电流。本集成保留两位小数功率精度，状态低 7 位为零时按原集成约定视为空闲并清零测量值。

例如 `0x95101503` 为 14.9 V、1.6 A、23.84 W，原始端口编码 0x15 不代表已确认的 AVS。

## 当前生成的实体

每个端口 `C1`、`C2`、`C3`、`A` 会生成以下实体：

- `voltage`
- `current`
- `power`
- `protocol`（使用握手协议名称；缺少握手协议时保留原始未知编码）
- `raw_hex`
- `supported_protocols`（历史实体 ID 保留，实际含义为握手协议，不是支持协议列表）
- `binary_sensor.in_use`

## 安装

### 通过 HACS 安装

本仓库为独立维护版本，推荐通过 HACS 自定义存储库安装：

1. 点击下方按钮在 HACS 中打开本仓库，然后点击「下载」：

   [![View in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=htx996&repository=cuk-wifi-ha&category=integration)

2. 下载完成后重启 Home Assistant。
3. 点击下方按钮一键进入配置流程，依次选择来自 `Xiaomi Home` 的四个原始传感器：

   [![Add to Home Assistant](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start?domain=cuk_wifi_ha)

### 手动安装

1. 将仓库中的 `custom_components/cuk_wifi_ha` 复制到你的 Home Assistant 配置目录：

   ```text
   config/custom_components/cuk_wifi_ha
   ```

2. 重启 Home Assistant。
3. 进入 `设置 -> 设备与服务 -> 添加集成`。
4. 搜索 `CUK WiFi HA`。
5. 依次选择来自 `Xiaomi Home` 的四个原始传感器：
   - `C1 raw sensor`
   - `C2 raw sensor`
   - `C3 raw sensor`
   - `A raw sensor`
6. （可选）选择握手协议传感器，用于生成各端口的 `supported_protocols`（握手协议）实体：
   - `C1/C2 handshake sensor`（可选）
   - `C3/A handshake sensor`（可选）

> 握手传感器为可选输入。未配置时，对应的 `supported_protocols` 实体保持不可用（`unavailable`），其余实体不受影响。

## 使用说明

配置完成后，HA 中会出现一个新的虚拟设备，设备下包含解码后的端口实体。

推荐将以下原始实体作为输入：

- `sensor.xxx_port_one_info...` 对应 `C1`
- `sensor.xxx_port_two_info...` 对应 `C2`
- `sensor.xxx_port_three_info...` 对应 `C3`
- `sensor.xxx_port_four_info...` 对应 `A`

具体实体 ID 以你自己的 Xiaomi Home 集成为准。

如需生成各端口的 `supported_protocols`（握手协议）实体，可在配置中额外选择对应的握手协议传感器（可选字段）：

- `sensor.xxx_port_one_info...` 的握手传感器对应 `C1/C2 handshake`
- `sensor.xxx_port_three_info...` 的握手传感器对应 `C3/A handshake`

握手属性是 32 位数值，按高位到低位分别表示：前端口协议、前端口功率原始字节、后端口协议、后端口功率原始字节。不是位掩码。功率单位尚未验证，以属性 `handshake_power_raw` 保留，不作为实际功率。

例如 `0x072D000F` 表示 C1 握手协议 PD、功率原始字节 45；C2 协议未报告、功率原始字节 15。

## 握手协议映射

| 编码 | 协议 |
| --- | --- |
| 0x01 / 0x02 | 5V |
| 0x03 | QC |
| 0x04 | AFC |
| 0x05 | FCP |
| 0x06 | SCP |
| 0x07 | PD |
| 0x08 / 0x09 | PPS |
| 0x0A | UFCS |
| 0x0B | DC |
| 0x0C | AVS |

0x00 表示未报告可识别协议，其他未知值保留原始编码。以上枚举用于握手字段，不适用于端口信息 b1。

### 从 v0.2.x 升级

原有 domain、配置项和实体唯一 ID 保持不变。握手传感器未配置时，可在集成选项中补选 C1/C2 和 C3/A 握手源。原 `supported_protocols` 实体改为握手协议，原有自定义名称、自动化中的协议匹配条件可能需要调整。握手和端口数据独立更新，插拔瞬间可能短暂不同步。

## 开发

### 目录结构

```text
custom_components/cuk_wifi_ha/
  __init__.py
  binary_sensor.py
  config_flow.py
  const.py
  runtime.py
  decoder.py
  entity.py
  manifest.json
  sensor.py
  strings.json
  translations/zh-Hans.json
```

### 本地测试

项目内包含纯 Python 的解码单元测试：

```bash
pytest tests
```

## 路线图

- 增加 HACS 发布说明
- 持续验证不同固件版本下的协议编码差异

## 致谢

- 感谢 Home Assistant 社区和 `ha_xiaomi_home` 讨论区对原始数据字段问题的分析
- 感谢社区对 TA1208/AP01 端口编码规则的逆向验证

## License

MIT
