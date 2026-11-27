import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"

export default function App() {
  return (
    <main className="flex min-h-screen items-center justify-center bg-zinc-950">
      <Card className="w-96">
        <CardHeader>
          <Badge variant="outline">Development</Badge>
          <CardTitle>RED LIGHT / GREEN LIGHT</CardTitle>
        </CardHeader>

        <CardContent className="flex flex-col gap-4">
          <div className="flex justify-center gap-4">
            <div className="size-12 rounded-full bg-red-500" />
            <div className="size-12 rounded-full bg-green-500" />
          </div>

          <Button className="w-full">Start simulation</Button>
        </CardContent>
      </Card>
    </main>
  )
}