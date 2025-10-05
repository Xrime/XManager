from __future__ import annotations
import random
import string
from dataclasses import dataclass


@dataclass
class PasswordOptions:
    length: int = 16
    use_upper: bool = True
    use_lower: bool = True
    use_digits: bool = True
    use_symbols: bool = True

    def validate(self) -> None:
        if self.length < 8:
            raise ValueError("Password length must be at least 8 characters")
        if not any([self.use_upper, self.use_lower, self.use_digits, self.use_symbols]):
            raise ValueError("Select at least one character category")


_SYMBOLS = "!@#$%^&*()-_=+[]{};:,.<>?/"  # curated to avoid ambiguous chars

def generate_password(options: PasswordOptions) -> str:
    options.validate()
    pools = []
    if options.use_upper:
        pools.append(string.ascii_uppercase)
    if options.use_lower:
        pools.append(string.ascii_lowercase)
    if options.use_digits:
        pools.append(string.digits)
    if options.use_symbols:
        pools.append(_SYMBOLS)
    password_chars = [random.choice(pool) for pool in pools]
    all_chars = "".join(pools)
    remaining = options.length - len(password_chars)
    password_chars.extend(random.choice(all_chars) for _ in range(remaining))
    random.shuffle(password_chars)
    return "".join(password_chars)
