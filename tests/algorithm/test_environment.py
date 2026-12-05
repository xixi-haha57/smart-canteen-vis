import networkx as nx
import numpy as np
import pandas as pd
from scipy import sparse


def test_scientific_dependencies():
    edges = pd.DataFrame({"source": ["fixture-a"], "target": ["fixture-b"]})
    graph = nx.from_pandas_edgelist(edges, "source", "target")
    matrix = sparse.csr_matrix(nx.to_numpy_array(graph))
    np.testing.assert_array_equal(matrix.toarray(), [[0, 1], [1, 0]])
