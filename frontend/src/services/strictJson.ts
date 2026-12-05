// Parse with the platform JSON grammar, then check object keys before any
// duplicate can silently replace a value in the validated dataset.
export function parseDatasetJson(source: string): unknown {
  const data: unknown = JSON.parse(source)
  const containers: (Set<string> | null)[] = []
  for (const [token, colon] of source.matchAll(/"(?:[^"\\]|\\.)*"(\s*:)?|[{}\[\]]/g)) {
    if (token === '{') containers.push(new Set())
    else if (token === '[') containers.push(null)
    else if (token === '}' || token === ']') containers.pop()
    else if (colon) {
      const keys = containers.at(-1)!
      const key: string = JSON.parse(token.slice(0, -colon.length))
      if (keys.has(key)) throw new SyntaxError('JSON 对象包含重复字段')
      keys.add(key)
    }
  }
  return data
}
