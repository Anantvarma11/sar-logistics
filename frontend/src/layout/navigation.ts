import { ChartColumn, Database, House, Settings, Users } from 'lucide-react'

export const navigation = [
  { to: '/', label: 'Home', icon: House, showsDataset: false },
  { to: '/data-hub', label: 'Data Hub', icon: Database, showsDataset: true },
  { to: '/dashboard', label: 'Dashboard', icon: ChartColumn, showsDataset: true },
  { to: '/crm', label: 'CRM', icon: Users, showsDataset: false },
  { to: '/settings', label: 'Settings', icon: Settings, showsDataset: false },
]
