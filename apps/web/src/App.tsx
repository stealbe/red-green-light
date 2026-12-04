import { Dashboard } from "@/features/game/Dashboard"
import { connectEvents } from "@/services/ws"

export default function App() {
  return <Dashboard transport={connectEvents} />
}
