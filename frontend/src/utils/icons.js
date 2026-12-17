import {
  Activity,
  BookOpen,
  Bot,
  Camera,
  Cloud,
  Code2,
  Container,
  Cpu,
  Database,
  Download,
  Files,
  FileText,
  Film,
  FolderOpen,
  Gauge,
  Globe,
  HardDrive,
  Home,
  Image,
  KeyRound,
  Lock,
  MessageSquare,
  Music,
  Network,
  Router,
  Rss,
  Server,
  Settings,
  Shield,
  Terminal,
  Tv,
  Upload,
  Wifi,
} from 'lucide-vue-next'

// 32 curated Lucide icons for NAS & homelab dashboards (statically imported)
export const ICON_LIST = [
  { key: 'Server', label: '服务器', component: Server },
  { key: 'HardDrive', label: '硬盘存储', component: HardDrive },
  { key: 'Database', label: '数据库', component: Database },
  { key: 'Container', label: '容器', component: Container },
  { key: 'Cpu', label: '硬件', component: Cpu },
  { key: 'Network', label: '局域网', component: Network },
  { key: 'Router', label: '路由器', component: Router },
  { key: 'Wifi', label: '无线网', component: Wifi },
  { key: 'Globe', label: '通用网站', component: Globe },
  { key: 'Cloud', label: '私有云', component: Cloud },
  { key: 'FolderOpen', label: '文件夹', component: FolderOpen },
  { key: 'Files', label: '文档', component: Files },
  { key: 'Download', label: '下载', component: Download },
  { key: 'Upload', label: '同步上传', component: Upload },
  { key: 'Film', label: '影视', component: Film },
  { key: 'Tv', label: '电视直播', component: Tv },
  { key: 'Music', label: '音乐', component: Music },
  { key: 'Image', label: '相册', component: Image },
  { key: 'Camera', label: '监控', component: Camera },
  { key: 'BookOpen', label: '知识库', component: BookOpen },
  { key: 'Home', label: '智能家居', component: Home },
  { key: 'Shield', label: '安全过滤', component: Shield },
  { key: 'Lock', label: '密码库', component: Lock },
  { key: 'KeyRound', label: '密钥认证', component: KeyRound },
  { key: 'Terminal', label: '终端', component: Terminal },
  { key: 'Code2', label: '代码仓库', component: Code2 },
  { key: 'Activity', label: '状态监控', component: Activity },
  { key: 'Gauge', label: '测速仪表', component: Gauge },
  { key: 'Rss', label: '订阅', component: Rss },
  { key: 'MessageSquare', label: '消息通知', component: MessageSquare },
  { key: 'Bot', label: 'AI 助手', component: Bot },
  { key: 'Settings', label: '系统设置', component: Settings },
]

export const ICON_MAP = Object.fromEntries(
  ICON_LIST.map((item) => [item.key, item.component])
)

const ICON_ALIASES = {
  Code: Code2,
  FileText,
}

export function getLucideIcon(name) {
  return ICON_MAP[name] || ICON_ALIASES[name] || Globe
}

export const PRESET_COLORS = [
  '#3B82F6', // Blue
  '#0EA5E9', // Sky
  '#06B6D4', // Cyan
  '#10B981', // Emerald
  '#22C55E', // Green
  '#F59E0B', // Amber
  '#F97316', // Orange
  '#EF4444', // Red
  '#EC4899', // Pink
  '#8B5CF6', // Violet
]
