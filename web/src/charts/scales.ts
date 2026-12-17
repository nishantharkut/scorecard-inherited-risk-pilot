export function linear(domain: number, start: number, end: number) {
  return (value: number) => start + (value / domain) * (end - start)
}

export type Point = { x: number; y: number }

export function swarm(values: number[], scale: (value: number) => number, spacing: number, maxLane = Infinity) {
  const sorted = values
    .map((value, index) => ({ x: scale(value), y: 0, index }))
    .sort((a, b) => a.x - b.x)
  const points: Point[] = []
  let firstNeighbor = 0

  for (let index = 0; index < sorted.length; index++) {
    const point = sorted[index]
    while (firstNeighbor < index && point.x - sorted[firstNeighbor].x >= spacing) firstNeighbor++
    const neighbors = sorted.slice(firstNeighbor, index)

    let lane = 0
    while (lane <= maxLane) {
      const offset = Math.ceil(lane / 2) * (lane % 2 ? -1 : 1)
      point.y = offset * spacing
      if (neighbors.every((other) => Math.hypot(point.x - other.x, point.y - other.y) >= spacing - 0.01)) break
      lane++
    }

    points[point.index] = point
  }

  return points
}
