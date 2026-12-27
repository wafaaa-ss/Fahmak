"""Offline environment checks; never downloads models or retains test data."""
import importlib
import importlib.metadata as metadata
import json
import platform
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGES = {
    'numpy': 'numpy', 'pandas': 'pandas', 'scipy': 'scipy',
    'matplotlib': 'matplotlib', 'seaborn': 'seaborn', 'openpyxl': 'openpyxl',
    'scikit-learn': 'sklearn', 'joblib': 'joblib', 'torch': 'torch',
    'transformers': 'transformers', 'sentence-transformers': 'sentence_transformers',
    'datasets': 'datasets', 'huggingface-hub': 'huggingface_hub',
    'arabic-reshaper': 'arabic_reshaper', 'python-bidi': 'bidi',
    'jupyterlab': 'jupyterlab', 'ipykernel': 'ipykernel',
    'fastapi': 'fastapi', 'uvicorn': 'uvicorn', 'pydantic': 'pydantic',
    'python-multipart': 'python_multipart', 'python-dotenv': 'dotenv',
    'requests': 'requests', 'httpx': 'httpx', 'pytest': 'pytest', 'tqdm': 'tqdm',
}
DIRECTORIES = [
    'data/raw', 'data/processed', 'data/external', 'data/synthetic',
    'data/evaluation', 'data/audio', 'data/approved', 'notebooks',
    'models/intent_classifier', 'models/embeddings', 'src/preprocessing',
    'src/classification', 'src/embeddings', 'src/speech', 'src/llm',
    'src/utils', 'config', 'scripts', 'tests', 'reports/figures',
    'reports/metrics', 'docs',
]

def main():
    results = {'python': platform.python_version(), 'executable': sys.executable,
               'virtual_environment': sys.prefix != sys.base_prefix,
               'packages': {}, 'checks': {}, 'errors': []}
    def check(name, operation):
        try:
            operation()
            results['checks'][name] = True
        except Exception as exc:
            results['checks'][name] = False
            results['errors'].append(f'{name}: {type(exc).__name__}: {exc}')
    def require(condition, message):
        if not condition:
            raise AssertionError(message)
    check('python_311', lambda: require(sys.version_info[:2] == (3, 11), 'Python 3.11 required'))
    check('venv', lambda: require(results['virtual_environment'], 'Use isolated environment'))
    for distribution, module in PACKAGES.items():
        def load(distribution=distribution, module=module):
            importlib.import_module(module)
            results['packages'][distribution] = metadata.version(distribution)
        check(f'import:{distribution}', load)
    check('directories', lambda: require(all((ROOT / p).is_dir() for p in DIRECTORIES), 'Missing directories'))
    def notebooks():
        import nbformat
        from jupyter_client.kernelspec import KernelSpecManager
        paths = list((ROOT / 'notebooks').glob('*.ipynb'))
        require(len(paths) == 6, 'Expected six introductory notebooks')
        for path in paths:
            nbformat.validate(nbformat.read(path, as_version=4))
        spec = KernelSpecManager().get_kernel_spec('fahmak-ai')
        require(Path(spec.argv[0]).resolve() == Path(sys.executable).resolve(), 'Kernel uses another Python')
        results['jupyter_kernel'] = {'name': 'fahmak-ai', 'display_name': spec.display_name, 'executable': spec.argv[0]}
    check('notebooks_and_kernel_registration', notebooks)
    def numeric():
        import numpy as np
        require(np.array_equal(np.array([1, 2]) * 2, [2, 4]), 'NumPy calculation failed')
    check('numpy_calculation', numeric)
    def roundtrip_and_classifier():
        import pandas as pd
        import joblib
        import numpy as np
        from sklearn.datasets import load_iris
        from sklearn.linear_model import LogisticRegression
        from sklearn.model_selection import train_test_split
        from sklearn.metrics import accuracy_score
        with tempfile.TemporaryDirectory(prefix='fahmak-smoke-') as folder:
            folder = Path(folder)
            text = 'فاهمك: أحتاج إلى مساعدة'
            frame = pd.DataFrame({'text': [text]})
            frame.to_csv(folder / 'arabic.csv', index=False, encoding='utf-8')
            require(pd.read_csv(folder / 'arabic.csv', encoding='utf-8').iloc[0, 0] == text, 'Arabic CSV roundtrip failed')
            x, y = load_iris(return_X_y=True)
            xt, xv, yt, yv = train_test_split(x, y, test_size=0.25, stratify=y, random_state=42)
            model = LogisticRegression(max_iter=300, random_state=42).fit(xt, yt)
            predictions = model.predict(xv)
            joblib.dump(model, folder / 'smoke.joblib')
            require(np.array_equal(predictions, joblib.load(folder / 'smoke.joblib').predict(xv)), 'Saved predictions changed')
            accuracy = accuracy_score(yv, predictions)
            require(accuracy >= 0.8, 'Built-in Iris smoke test accuracy below threshold')
            results['smoke_test'] = {'dataset': 'sklearn built-in Iris (not Fahmak)', 'held_out_accuracy': accuracy, 'test_samples': len(yv)}
    check('arabic_csv_and_classifier_roundtrip', roundtrip_and_classifier)
    def torch_check():
        import torch
        require(torch.equal(torch.tensor([1, 2]) + 1, torch.tensor([2, 3])), 'Tensor operation failed')
        results['torch'] = {'cuda_available': torch.cuda.is_available(), 'cuda_build': torch.version.cuda, 'device': 'cpu'}
        require(torch.version.cuda is None, 'Expected CPU-only PyTorch')
    check('torch_cpu', torch_check)
    report = ROOT / 'reports/metrics/environment.json'
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(results, ensure_ascii=True, indent=2))
    return 1 if results['errors'] else 0

if __name__ == '__main__':
    raise SystemExit(main())
