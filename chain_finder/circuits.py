import numpy as np
from qiskit import QuantumCircuit, transpile
from qiskit.circuit.library import UnitaryGate

WAIT_LABEL = "wait"


def wait_gate():
    return UnitaryGate(np.eye(2), label=WAIT_LABEL)


def memory_circuit(backend, chain, bit):
    d0, a0, d1, a1, d2 = range(5)

    prep = QuantumCircuit(5, 5)
    if bit:
        prep.x([d0, d1, d2])

    check = QuantumCircuit(5, 5)
    check.cx(d0, a0)
    check.cx(d1, a0)
    check.cx(d1, a1)
    check.cx(d2, a1)
    check.measure([a0, a1, d0, d1, d2], [0, 1, 2, 3, 4])

    prep_t = transpile(prep, backend=backend, initial_layout=list(chain), optimization_level=0)
    check_t = transpile(check, backend=backend, initial_layout=list(chain),
                        optimization_level=1, seed_transpiler=1)

    full = prep_t.copy()
    for q in (chain[0], chain[2], chain[4]):
        full.append(wait_gate(), [q])
    full.compose(check_t, inplace=True)
    full.name = f"chain_{'-'.join(map(str, chain))}_bit{bit}"
    return full


def bare_qubit_circuit(backend, qubit, bit):
    qc = QuantumCircuit(1, 1)
    if bit:
        qc.x(0)
    qc_t = transpile(qc, backend=backend, initial_layout=[qubit], optimization_level=0)
    qc_t.append(wait_gate(), [qubit])
    qc_t.measure(qubit, 0)
    qc_t.name = f"bare_{qubit}_bit{bit}"
    return qc_t


def drawable_circuit(bit=1):
    qc = QuantumCircuit(5, 5)
    qc.barrier(label="prepare")
    if bit:
        qc.x([0, 2, 4])
    qc.barrier(label="idle (memory)")
    for q in (0, 2, 4):
        qc.id(q)
    qc.barrier(label="syndrome")
    qc.cx(0, 1)
    qc.cx(2, 1)
    qc.cx(2, 3)
    qc.cx(4, 3)
    qc.measure([1, 3, 0, 2, 4], [0, 1, 2, 3, 4])
    return qc
