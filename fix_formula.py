#!/usr/bin/env python3
"""Fix up the generated qlever-control formula."""

import re
import subprocess
from pathlib import Path

# The Python of the formula must be the one that Homebrew's python-matplotlib
# uses, because the venv can only import packages installed for its own Python.
# Check with `brew deps python-matplotlib` and update this when it changes.
PYTHON_VERSION = "python@3.15"

formula_path = Path("Formula/qlever-control.rb")
patches_dir = Path("Patches")
content = formula_path.read_text()

# Rename class from Qlever to QleverControl
content = re.sub(r"class Qlever <", "class QleverControl <", content)

# Fix description
content = re.sub(
    r'desc "Shiny new formula"',
    'desc "Command-line tool for QLever graph database"',
    content,
)

# Fix homepage
content = re.sub(
    r'homepage ".*?"',
    'homepage "https://github.com/qlever-dev/qlever-control"',
    content,
)

# Add license after homepage if not present
if 'license "' not in content:
    content = re.sub(
        r'(homepage "https://github.com/qlever-dev/qlever-control")',
        r'\1\n  license "Apache-2.0"',
        content,
    )


def get_sha256(file_path: Path) -> str:
    """Get sha256 hash of a file."""
    result = subprocess.run(
        ["sha256sum", str(file_path)], capture_output=True, text=True, check=True
    )
    return result.stdout.split()[0]


# Fix Python dependency: poet generates "python3" but Homebrew needs versioned
content = re.sub(r'depends_on "python3"', f'depends_on "{PYTHON_VERSION}"', content)

# The qlever[plot] extras come from Homebrew formulas instead of resources:
# the venv sees them via --system-site-packages, and python-matplotlib has no
# sdist-buildable resource equivalent worth maintaining.
for dep in ("numpy", "python-matplotlib"):
    if f'depends_on "{dep}"' not in content:
        content = re.sub(
            rf'( *)(depends_on "{re.escape(PYTHON_VERSION)}")',
            rf'\1depends_on "{dep}"\n\1\2',
            content,
        )

# Remove explicit virtualenv_create line (virtualenv_install_with_resources handles it)
content = re.sub(r' *virtualenv_create\(libexec, "python3[^"]*"\)\n', "", content)

# Add patch blocks before def install if not present
if "patch do" not in content:
    patch_files = [
        (
            "disable-autocompletion-warning.patch",
            "Disable argcomplete warning for Homebrew installations",
        ),
        (
            "qleverfile-use-native-system.patch",
            "Run QLever natively by default (`--system` and `setup-config`)",
        ),
        (
            "stop-tailing-permission-error.patch",
            "Ignore EPERM when stopping the log tail on macOS (until qlever-control 0.7.1)",
        ),
    ]

    patch_blocks = []
    for patch_file, comment in patch_files:
        patch_path = patches_dir / patch_file
        if patch_path.exists():
            sha256 = get_sha256(patch_path)
            patch_blocks.append(
                f"""  # {comment}
  patch do
    url "file://#{{File.expand_path('../Patches/{patch_file}', __dir__)}}"
    sha256 "{sha256}"
  end"""
            )

    if patch_blocks:
        patch_section = "\n\n" + "\n\n".join(patch_blocks) + "\n"
        content = re.sub(r"(\n  def install)", patch_section + r"\1", content)

# Add shell completion installation if not present
if "generate_completions_from_executable" not in content:
    shell_completion_block = """

    # Install shell completions for both commands. The files are named after
    # the command, and the shell is passed as `--shell=<shell>`.
    %w[qlever qeval].each do |script|
      generate_completions_from_executable(
        libexec/"bin/register-python-argcomplete", script,
        base_name: script, shell_parameter_format: :arg,
        shells: [:bash, :zsh, :fish]
      )
    end"""
    content = re.sub(
        r"(virtualenv_install_with_resources)\n(  end)",
        r"\1" + shell_completion_block + r"\n\2",
        content,
    )

# Fix test block (poet generates "test do\n    false\n  end")
content = re.sub(
    r"test do.*?end",
    "test do\n"
    '    assert_match version.to_s, shell_output("#{bin}/qlever --version")\n'
    '    assert_match version.to_s, shell_output("#{bin}/qeval --version")\n'
    '    system libexec/"bin/python", "-c", "import matplotlib, numpy"\n'
    "  end",
    content,
    flags=re.DOTALL,
)

formula_path.write_text(content)
print("Formula fixed successfully")
