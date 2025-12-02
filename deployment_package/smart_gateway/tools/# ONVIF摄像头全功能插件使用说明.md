# ONVIF摄像头全功能插件使用说明

## 功能概述

本插件实现了完整的ONVIF摄像头控制功能，包括：

1. **PTZ控制（云台控制）**
   - 连续移动（ContinuousMove）
   - 绝对移动（AbsoluteMove）
   - 相对移动（RelativeMove）
   - 停止（Stop）
   - 调用预设位置（GotoPreset）
   - 获取预设位置列表

2. **流媒体播放**
   - 主码流播放（高分辨率）
   - 子码流播放（低分辨率，适合预览）
   - 快照显示（静态图片）

3. **设备管理**
   - ONVIF设备自动检测
   - 设备信息获取
   - 流地址配置

## 后端API接口

### 1. 检测ONVIF设备
```
POST /api/onvif/detect
Body: {
  "ip": "192.168.0.175",
  "username": "admin",
  "password": "admin"
}
```

### 2. PTZ控制 - 连续移动
```
POST /api/onvif/ptz/continuous-move
Body: {
  "ip": "192.168.0.175",
  "port": 8080,
  "username": "admin",
  "password": "admin",
  "profileToken": "MainStreamProfileToken",
  "pan": 0.5,      // 水平速度 (-1.0 到 1.0)
  "tilt": 0.0,     // 垂直速度 (-1.0 到 1.0)
  "zoom": 0.0,     // 变焦速度 (0.0 到 1.0)
  "timeout": 10    // 超时时间（秒）
}
```

### 3. PTZ控制 - 绝对移动
```
POST /api/onvif/ptz/absolute-move
Body: {
  "ip": "192.168.0.175",
  "port": 8080,
  "username": "admin",
  "password": "admin",
  "profileToken": "MainStreamProfileToken",
  "pan": 0.5,      // 水平位置 (0.0 到 1.0)
  "tilt": 0.3,     // 垂直位置 (0.0 到 1.0)
  "zoom": 0.5      // 变焦位置 (0.0 到 1.0)
}
```

### 4. PTZ控制 - 相对移动
```
POST /api/onvif/ptz/relative-move
Body: {
  "ip": "192.168.0.175",
  "port": 8080,
  "username": "admin",
  "password": "admin",
  "profileToken": "MainStreamProfileToken",
  "pan": 0.1,      // 水平偏移 (-1.0 到 1.0)
  "tilt": 0.1,     // 垂直偏移 (-1.0 到 1.0)
  "zoom": 0.1      // 变焦偏移 (-1.0 到 1.0)
}
```

### 5. PTZ控制 - 停止
```
POST /api/onvif/ptz/stop
Body: {
  "ip": "192.168.0.175",
  "port": 8080,
  "username": "admin",
  "password": "admin",
  "profileToken": "MainStreamProfileToken"
}
```

### 6. PTZ控制 - 调用预设位置
```
POST /api/onvif/ptz/goto-preset
Body: {
  "ip": "192.168.0.175",
  "port": 8080,
  "username": "admin",
  "password": "admin",
  "profileToken": "MainStreamProfileToken",
  "presetToken": "1"  // 预设位置Token
}
```

### 7. 获取预设位置列表
```
GET /api/onvif/ptz/presets?ip=192.168.0.175&port=8080&username=admin&password=admin&profileToken=MainStreamProfileToken
```

### 8. 获取快照
```
GET /api/onvif/snapshot?url=http://192.168.0.175:80/tmpfs/auto.jpg
```

## 前端组件使用

### OnvifCameraPlayer 组件

在设备详情页或流媒体管理页面中使用：

```vue
<template>
  <OnvifCameraPlayer
    :ip="device.onvifIp"
    :port="8080"
    :username="'admin'"
    :password="'admin'"
    :profile-token="'MainStreamProfileToken'"
    :main-stream-url="'rtsp://admin:admin@192.168.0.175:554/11'"
    :sub-stream-url="'rtsp://admin:admin@192.168.0.175:554/12'"
    :snapshot-url="'http://192.168.0.175:80/tmpfs/auto.jpg'"
    :ptz-enabled="true"
  />
</template>

<script setup>
import OnvifCameraPlayer from '@/components/OnvifCameraPlayer.vue'
</script>
```

### 组件属性

| 属性 | 类型 | 必填 | 说明 |
|------|------|------|------|
| ip | string | 是 | ONVIF设备IP地址 |
| port | number | 否 | ONVIF端口，默认8080 |
| username | string | 否 | ONVIF认证用户名 |
| password | string | 否 | ONVIF认证密码 |
| profileToken | string | 否 | 媒体配置文件Token |
| mainStreamUrl | string | 否 | 主码流RTSP地址 |
| subStreamUrl | string | 否 | 子码流RTSP地址 |
| snapshotUrl | string | 否 | 快照URL |
| ptzEnabled | boolean | 否 | 是否启用PTZ控制，默认true |

## 使用流程

### 1. 添加摄像头设备

1. 进入"设备管理" -> "新建设备"
2. 选择设备类型为"摄像头"
3. 输入ONVIF IP地址
4. 点击"检测设备"按钮
5. 系统自动获取设备信息并填充表单
6. 配置WebRTC地址和快照地址（可选）
7. 保存设备

### 2. 查看和控制摄像头

1. 进入设备详情页
2. 在"摄像头控制"区域可以看到：
   - 视频播放区域（快照或流）
   - 流切换控制（主码流/子码流/快照）
   - PTZ控制面板（如果设备支持）

### 3. PTZ控制操作

#### 方向控制
- 点击方向按钮（上、下、左、右、左上、右上、左下、右下）
- 按住按钮持续移动，松开停止
- 点击中心按钮立即停止

#### 变焦控制
- 点击"放大"或"缩小"按钮进行连续变焦
- 使用滑块进行精确变焦控制

#### 预设位置
- 系统自动加载设备的预设位置列表
- 点击预设位置按钮快速切换到该位置

## RTSP流地址格式

根据分析报告，RTSP流地址格式为：

- **主码流**: `rtsp://用户名:密码@IP:554/11`
- **子码流**: `rtsp://用户名:密码@IP:554/12`

例如：
```
rtsp://admin:admin@192.168.0.175:554/11  // 主码流
rtsp://admin:admin@192.168.0.175:554/12  // 子码流
```

## 快照地址格式

根据分析报告，快照地址格式为：
```
http://IP:80/tmpfs/auto.jpg
```

带认证的完整URL：
```
http://用户名:密码@IP:80/tmpfs/auto.jpg
```

例如：
```
http://admin:admin@192.168.0.175:80/tmpfs/auto.jpg
```

## 注意事项

1. **RTSP流播放**
   - 浏览器不支持直接播放RTSP流
   - 需要后端服务将RTSP转换为HLS或WebRTC
   - 当前版本主要支持快照模式

2. **PTZ控制**
   - 确保设备支持PTZ功能
   - 需要正确的ProfileToken（通常为"MainStreamProfileToken"或"SecondStreamProfileToken"）
   - 控制速度值范围：-1.0 到 1.0

3. **认证信息**
   - 默认用户名和密码为"admin"
   - 建议在生产环境中修改默认密码
   - 认证信息需要正确配置才能正常使用

4. **网络要求**
   - 确保设备与服务器在同一网络或可访问
   - ONVIF服务通常运行在8080端口
   - RTSP流通常运行在554端口

## 技术实现

### 后端实现
- 使用SOAP协议直接调用ONVIF服务
- 通过HTTP Basic认证进行身份验证
- 构建标准ONVIF SOAP请求

### 前端实现
- Vue 3 + TypeScript
- Element Plus UI组件
- HLS.js用于视频流播放（需要后端转换）
- 响应式设计，支持移动端

## 后续优化建议

1. **RTSP转HLS服务**
   - 使用FFmpeg将RTSP流转换为HLS
   - 提供实时流转换API
   - 支持多路流同时转换

2. **WebRTC支持**
   - 集成WebRTC推流功能
   - 支持低延迟实时视频传输
   - 优化移动端体验

3. **预设位置管理**
   - 支持保存自定义预设位置
   - 预设位置命名和分组
   - 预设位置预览图

4. **录像功能**
   - 支持录像回放
   - 录像片段管理
   - 时间轴导航

5. **多路监控**
   - 支持多路摄像头同时监控
   - 画面分割显示
   - 轮巡功能

## 故障排除

### PTZ控制无响应
1. 检查设备是否支持PTZ功能
2. 确认ProfileToken是否正确
3. 检查网络连接
4. 查看后端日志确认SOAP请求是否成功

### 快照无法加载
1. 检查快照URL是否正确
2. 确认认证信息是否正确
3. 检查设备是否在线
4. 尝试在浏览器中直接访问URL

### 流播放失败
1. 确认RTSP地址格式正确
2. 检查网络连接
3. 确认设备支持RTSP流
4. 查看是否需要后端转换服务

## 更新日志

### v1.0.0 (2025-11-25)
- ✅ 实现完整的PTZ控制功能
- ✅ 支持快照显示
- ✅ 支持预设位置管理
- ✅ 集成到设备详情页
- ✅ 响应式控制面板

