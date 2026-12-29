#pragma once
#include <cstdio>
#include <cstdlib>
#include <iostream>
#define CHECK(c) do { if (!(c)) { std::cerr << __FILE__ << ":" << __LINE__ << ": " << #c << "\n"; std::exit(1); } } while (0)
#define SAME(a, b) do { auto a_ = (a); decltype(a_) b_ = (b); if (!(a_ == b_)) { std::cerr << __FILE__ << ":" << __LINE__ << ": " << #a << " = " << a_ << ", expected " << b_ << "\n"; std::exit(1); } } while (0)
