from qiskit_ibm_runtime.fake_provider import FakeBrisbane


def load_backend():
    return FakeBrisbane()


def neighbours(backend):
    adj = {q: set() for q in range(backend.num_qubits)}
    for a, b in backend.target["ecr"].keys():
        adj[a].add(b)
        adj[b].add(a)
    return adj


def all_chains(backend, length=5):
    adj = neighbours(backend)
    found = set()

    def walk(path):
        if len(path) == length:
            key = tuple(path) if path[0] < path[-1] else tuple(reversed(path))
            found.add(key)
            return
        for nxt in adj[path[-1]]:
            if nxt not in path:
                walk(path + [nxt])

    for q in range(backend.num_qubits):
        walk([q])
    return sorted(found)


def calibration(backend):
    t = backend.target
    qubits = {}
    for q in range(backend.num_qubits):
        props = backend.qubit_properties(q)
        qubits[q] = {
            "t1": props.t1,
            "t2": props.t2,
            "readout": t["measure"][(q,)].error,
            "sx": t["sx"][(q,)].error,
        }
    links = {}
    for (a, b), p in t["ecr"].items():
        links[frozenset((a, b))] = p.error
    return qubits, links
