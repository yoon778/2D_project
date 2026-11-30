// Native-resolution steel crowbar. Its handle uses the same grip as the bat.
const outline = [21, 20, 27, 255]
const steel = [113, 131, 143, 255]
const edge = [177, 194, 199, 255]

function stroke(pixels, size, start, end, radius, color) {
  const dx = end[0] - start[0], dy = end[1] - start[1]
  const lengthSquared = dx * dx + dy * dy
  for (let y = Math.max(0, Math.floor(Math.min(start[1], end[1]) - radius));
    y <= Math.min(size - 1, Math.ceil(Math.max(start[1], end[1]) + radius)); y++) {
    for (let x = Math.max(0, Math.floor(Math.min(start[0], end[0]) - radius));
      x <= Math.min(size - 1, Math.ceil(Math.max(start[0], end[0]) + radius)); x++) {
      const along = lengthSquared ? Math.max(0, Math.min(1,
        ((x - start[0]) * dx + (y - start[1]) * dy) / lengthSquared)) : 0
      if ((x - start[0] - along * dx) ** 2 + (y - start[1] - along * dy) ** 2 <= radius ** 2) {
        pixels.set(color, (y * size + x) * 4)
      }
    }
  }
}

function drawCrowbar(pixels, size, grip, tip) {
  const dx = tip[0] - grip[0], dy = tip[1] - grip[1]
  const axisLength = Math.hypot(dx, dy)
  if (!Number.isFinite(axisLength) || axisLength <= 0) throw new Error('Invalid crowbar grip axis')
  const length = Math.max(12, axisLength * .79)
  const x = dx / axisLength, y = dy / axisLength
  const point = (along, across) => [grip[0] + x * along - y * across, grip[1] + y * along + x * across]
  const handle = point(-2, 0), shaft = point(length - 2, 0)
  const bend = point(length, 2), claw = point(length - 1, 5)
  const sections = [[handle, shaft], [shaft, bend], [bend, claw]]
  for (const [a, b] of sections) stroke(pixels, size, a, b, 1.55, outline)
  for (const [a, b] of sections) stroke(pixels, size, a, b, .70, steel)
  stroke(pixels, size, point(4, -.4), point(length - 3, -.4), .55, edge)
  stroke(pixels, size, bend, claw, .70, edge)
}

module.exports = {drawCrowbar}
