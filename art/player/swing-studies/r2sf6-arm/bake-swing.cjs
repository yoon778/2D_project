const assert = require('node:assert/strict')
const fs = require('node:fs/promises')
const path = require('node:path')
const sharp = require('sharp')
const {poses} = require('./blender-front-right-poses.json')
const {buildStationaryCells} = require('../../r2sf-front-right.cjs')

const batLength = 20
const plantedFeet = [[46, 74], [56, 73]]

const cellSize = 96
const output = path.resolve(__dirname, '../../../../game/assets/combat/r2sf8-swing-front-right.png')

async function bake(file, empty) {
  const {cells, contacts, pixels, width, height} = await buildStationaryCells(poses, poses.length, {empty})
  assert.deepEqual([width, height], [1728, 96])
  assert.equal(new Set(cells.map(cell => cell.toString('base64'))).size, poses.length - 1)
  assert(cells[13].equals(cells[0]), 'last recovery cell matches idle exactly')
  assert(contacts.every(({left, right}) => right && (empty || left)), 'hands hold their equipment')
  for (const pose of poses.filter(Boolean)) {
    const [shoulder, elbow, wrist] = pose.right
    assert.deepEqual(pose.shoulder, shoulder, 'shoulder shares the upper arm joint')
    assert(Math.hypot(wrist[0] - elbow[0], wrist[1] - elbow[1]) >= 3, 'visible forearm')
    assert(Math.hypot(wrist[0] - pose.grip[0], wrist[1] - pose.grip[1]) <= 4, 'hand joins the forearm')
    assert(Math.abs(Math.hypot(pose.tip[0] - pose.grip[0], pose.tip[1] - pose.grip[1]) - batLength) <= .65,
      'bat length stays fixed within pixel rounding')
    assert.deepEqual(pose.feet, plantedFeet, 'planted feet through the stationary swing')
  }
  // Integer pixel projections round both ends of a twenty-pixel weapon.
  const angleTolerance = 2 * Math.asin(1 / batLength)
  const swingAngles = poses.slice(1,11).map(({grip, tip}) =>
    Math.atan2(tip[1] - grip[1], tip[0] - grip[0]))
  for (const [index, angle] of swingAngles.slice(1).entries()) {
    const change = (angle - swingAngles[index] + 2 * Math.PI) % (2 * Math.PI)
    assert(change > 0 && change <= Math.PI / 3 + angleTolerance, 'swing follows one continuous arc')
  }
  for (const cell of cells) {
    for (const [row, left, right] of [[80,42,51], [79,52,62]]) {
      const start = (row * cellSize + left) * 4, end = (row * cellSize + right + 1) * 4
      assert(cell.subarray(start, end).equals(cells[0].subarray(start, end)), 'planted sole pixels')
    }
    for (let i = 0; i < cellSize; i++) {
      for (const pixel of [i, cellSize * (cellSize - 1) + i, cellSize * i, cellSize * (i + 1) - 1]) {
        assert.equal(cell[pixel * 4 + 3], 0, 'cell edge clips sprite')
      }
    }
  }
  if (process.argv.includes('--check')) {
    const actual = await sharp(await fs.readFile(file)).ensureAlpha().raw().toBuffer({resolveWithObject: true})
    assert.deepEqual([actual.info.width, actual.info.height], [width, height])
    assert(actual.data.equals(pixels), 'game sheet matches the authored swing')
  } else {
    await sharp(pixels, {raw: {width, height, channels: 4}}).png().toFile(file)
  }
  console.log(file)
}

async function main() {
  await bake(output, false)
  await bake(output.replace(/\.png$/, '-empty.png'), true)
}

if (require.main === module) main().catch(error => { console.error(error); process.exitCode = 1 })
module.exports = {poses}
