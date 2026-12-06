"""Right filtration for component maps, using an incidence-tree basis.

A distinguished zero vertex turns coordinate vectors into tree edges. The span
of the first i edges consists of differences within its forest components.
Forward images contract endpoints. Backward preimages first add the kernel,
then lift an old edge only when it joins two blocks that both meet the image.
"""

from dataclasses import dataclass

from .graphs import Forest


@dataclass(frozen=True, order=True)
class Interval:
    birth: int
    stop: int  # Exclusive index; len(layers) represents right censoring.


def persistence(dimensions, arrows):
    dimensions = list(dimensions)
    if not dimensions:
        return []
    # Index 0 is the distinguished zero vertex, components are shifted by one.
    basis = [(0, i, 0) for i in range(1, dimensions[0] + 1)]
    closed = []
    for step, ((forward, mapping), size) in enumerate(zip(arrows, dimensions[1:], strict=True), 1):
        target = [0, *(i + 1 for i in mapping)]
        next_basis = []
        if forward:
            forest = Forest(size + 1)
            for a, b, birth in basis:
                a, b = target[a], target[b]
                if forest.root(a) == forest.root(b):
                    closed.append(Interval(birth, step))
                else:
                    forest.join(a, b)
                    next_basis.append((a, b, birth))
            for i in range(1, size + 1):
                if forest.root(0) != forest.root(i):
                    forest.join(0, i)
                    next_basis.append((0, i, step))
        else:
            forest = Forest(dimensions[step - 1] + 1)
            reps = {0: 0}
            for i, old in enumerate(target[1:], 1):
                if old in reps:
                    next_basis.append((reps[old], i, step))
                else:
                    reps[old] = i
            for a, b, birth in basis:
                a, b = forest.root(a), forest.root(b)
                left, right = reps.pop(a, None), reps.pop(b, None)
                root = forest.join(a, b)
                if left is not None and right is not None:
                    next_basis.append((left, right, birth))
                else:
                    closed.append(Interval(birth, step))
                representative = left if left is not None else right
                if representative is not None:
                    reps[root] = representative
        if len(next_basis) != size:
            raise ArithmeticError("Right filtration has invalid dimension")
        basis = next_basis
    return sorted(closed + [Interval(birth, len(dimensions)) for _, _, birth in basis])
