import { ChartColumn, Database, House, Settings, Users } from 'lucide-react'

export const navigation = [
  { to: '/', label: 'Home', icon: House },
  { to: '/data-hub', label: 'Data Hub', icon: Database },
  { to: '/dashboard', label: 'Dashboard', icon: ChartColumn },
  { to: '/crm', label: 'CRM', icon: Users },
  { to: '/settings', label: 'Settings', icon: Settings },
]
