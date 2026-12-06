"""Deterministic barcode-forest paths (Dey–Hou, ZigzagNetVis §V-A)."""

from dataclasses import dataclass, field

from .persistence import Interval


@dataclass(eq=False)
class Branch:
    step: int
    members: tuple
    parent: 'Branch | None' = None
    children: set = field(default_factory=set)

    def attach(self, parent):
        if self.parent is not None:
            self.parent.children.discard(self)
        self.parent = parent
        if parent is not None:
            parent.children.add(self)


def _cut(path, replacements=()):
    """Prune one branch path, gluing surviving side branches when merging a tree."""
    for index, branch in enumerate(path):
        replacement = replacements[index] if replacements else None
        for child in tuple(branch.children):
            if index == 0 or child is not path[index - 1]:
                child.attach(replacement)
        branch.attach(None)


def _merge(left, right, stop):
    a, b = left, right
    lpath, rpath = [], []
    while a is not b:
        lpath.append(a)
        rpath.append(b)
        if a.parent is None or b.parent is None:
            if a.parent is None and b.parent is None:
                keep_left = (len(left.members), left.members) >= (len(right.members), right.members)
            else:
                keep_left = b.parent is None
            keep, remove = (lpath, rpath) if keep_left else (rpath, lpath)
            _cut(remove, keep)
            return keep[0], _bar(remove, stop)
        a, b = a.parent, b.parent
    # Same root: close the branch born at the split, preferring to keep
    # the path with larger membership at the split's first distinct layer.
    keep_left = (len(lpath[-1].members), lpath[-1].members) >= (len(rpath[-1].members), rpath[-1].members)
    keep, remove = (lpath, rpath) if keep_left else (rpath, lpath)
    _cut(remove, keep)
    return keep[0], _bar(remove, stop)


def _bar(reversed_path, stop):
    members = tuple(branch.members for branch in reversed(reversed_path))
    return Interval(reversed_path[-1].step, stop), members


def color_paths(layers, arrows):
    leaves = [Branch(0, group) for group in layers[0]]
    output = []
    for step, ((forward, mapping), groups) in enumerate(zip(arrows, layers[1:], strict=True), 1):
        if forward:
            parents = [None] * len(groups)
            for leaf, target in zip(leaves, mapping, strict=True):
                if parents[target] is None:
                    parents[target] = leaf
                else:
                    parents[target], bar = _merge(parents[target], leaf, step)
                    output.append(bar)
        else:
            parents = [leaves[target] for target in mapping]
            survivors = set(parents)
            for leaf in leaves:
                if leaf in survivors:
                    continue
                path = [leaf]
                while path[-1].parent is not None and len(path[-1].parent.children) == 1:
                    path.append(path[-1].parent)
                _cut(path)
                output.append(_bar(path, step))
        leaves = [Branch(step, group) for group in groups]
        for leaf, parent in zip(leaves, parents, strict=True):
            leaf.attach(parent)

    roots = set()
    for leaf in leaves:
        while leaf.parent is not None:
            leaf = leaf.parent
        roots.add(leaf)
    while roots:
        root = min(roots, key=lambda node: (node.step, node.members))
        roots.remove(root)
        path = [root]
        while path[-1].children:
            branch = max(path[-1].children, key=lambda node: (len(node.members), node.members))
            roots.update(path[-1].children - {branch})
            path.append(branch)
        reverse = path[::-1]
        _cut(reverse)
        output.append(_bar(reverse, len(layers)))
    return sorted(output)


def verify_colors(layers, expected, paths):
    if sorted(bar for bar, _ in paths) != expected:
        raise ArithmeticError("Barcode forest intervals disagree with exact H0")
    seen = [set() for _ in layers]
    for bar, path in paths:
        if len(path) != bar.stop - bar.birth:
            raise ArithmeticError("A colored path does not cover its interval")
        previous = set()
        for offset, members in enumerate(path):
            step = bar.birth + offset
            if members in seen[step] or (offset and previous.isdisjoint(members)):
                raise ArithmeticError("Colored memberships overlap or break continuity")
            seen[step].add(members)
            previous = set(members)
    if any(found != set(components) for found, components in zip(seen, layers, strict=True)):
        raise ArithmeticError("Colored paths do not partition a layer")
