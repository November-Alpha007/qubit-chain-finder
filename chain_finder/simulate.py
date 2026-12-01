from qiskit_aer import AerSimulator
from qiskit_aer.noise import NoiseModel, thermal_relaxation_error

from .circuits import WAIT_LABEL


def build_simulator(backend, idle_time):
    nm = NoiseModel.from_backend(backend)
    for q in range(backend.num_qubits):
        props = backend.qubit_properties(q)
        t1 = props.t1
        t2 = min(props.t2, 2 * t1)
        nm.add_quantum_error(thermal_relaxation_error(t1, t2, idle_time), WAIT_LABEL, [q])
    return AerSimulator(noise_model=nm)


def logical_error(counts, bit):
    wrong = 0
    total = 0
    for key, n in counts.items():
        ones = key[:3].count("1")
        majority = 1 if ones >= 2 else 0
        if majority != bit:
            wrong += n
        total += n
    return wrong / total


def bare_error(counts, bit):
    total = sum(counts.values())
    return counts.get(str(1 - bit), 0) / total


def run(sim, circuits, shots, seed):
    return sim.run(circuits, shots=shots, seed_simulator=seed).result()
