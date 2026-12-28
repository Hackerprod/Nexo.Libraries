// Leer en orden lógico y convertir a las matrices por columnas antes de medir.
#include <Eigen/Core>
#include <Eigen/Geometry>
#include <Eigen/Cholesky>
#include <Eigen/LU>
#include <array>
#include <bit>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

using namespace Eigen;
using Clock = std::chrono::steady_clock;
static_assert(EIGEN_WORLD_VERSION == 3 && EIGEN_MAJOR_VERSION == 4 && EIGEN_MINOR_VERSION == 0);
static_assert(std::endian::native == std::endian::little);

struct Input {
    std::ifstream file;
    explicit Input(const char* path) : file(path, std::ios::binary) {
        file.exceptions(std::ios::badbit | std::ios::failbit);
    }
    template<class T>
    T read(int m = T::RowsAtCompileTime, int n = T::ColsAtCompileTime) {
        T x(m, n);
        for (int i = 0; i < m; ++i)
            for (int j = 0; j < n; ++j)
                file.read(reinterpret_cast<char*>(&x(i,j)), sizeof(double));
        return x;
    }
};

struct Trial {
    int op, m, k, n, reps;
    bool dump;

    void consume(double value, double& sum) const {
        if (dump) std::cout << std::bit_cast<uint64_t>(value) << '\n';
        sum += value;
    }

    template<class T>
    void consume_matrix(const T& x, double& sum) const {
        for (Index i = 0; i < x.rows(); ++i)
            for (Index j = 0; j < x.cols(); ++j)
                consume(x(i,j), sum);
    }

    template<class F>
    void measure(F body) const {
        double total = 0;
        auto start = Clock::now();
        for (int r = 0; r < reps; ++r) total += body(r % 2);
        auto ns = std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now() - start);
        if (!dump) std::cout << ns.count() << " " << std::bit_cast<uint64_t>(total) << '\n';
    }

    void fixed3(Input& input) const {
        std::array<std::vector<Vector3d>, 2> a, b;
        for (int j = 0; j < 2; ++j) {
            for (int i = 0; i < m; ++i) a[j].push_back(input.read<Vector3d>());
            for (int i = 0; i < m; ++i) b[j].push_back(input.read<Vector3d>());
        }
        measure([&](int j) {
            double sum = 0;
            for (int i = 0; i < m; ++i) {
                if (op == 1) consume(a[j][i].dot(b[j][i]), sum);
                else {
                    Vector3d v = a[j][i].cross(b[j][i]);
                    consume_matrix(v, sum);
                }
            }
            return sum;
        });
    }

    template<class T>
    void fixed4(Input& input) const {
        std::array<std::vector<Matrix4d>, 2> a;
        std::array<std::vector<T>, 2> b;
        for (int j = 0; j < 2; ++j) {
            for (int i = 0; i < m; ++i) a[j].push_back(input.read<Matrix4d>());
            for (int i = 0; i < m; ++i) b[j].push_back(input.read<T>());
        }
        measure([&](int j) {
            double sum = 0;
            for (int i = 0; i < m; ++i) {
                T x = a[j][i] * b[j][i];
                consume_matrix(x, sum);
            }
            return sum;
        });
    }

    void products(Input& input) const {
        std::array<MatrixXd, 2> a, b;
        std::array<VectorXd, 2> x;
        for (int j = 0; j < 2; ++j) {
            a[j] = input.read<MatrixXd>(m,k);
            if (op == 5) x[j] = input.read<VectorXd>(k,1);
            else b[j] = input.read<MatrixXd>(k,n);
        }
        MatrixXd c(m,n);
        VectorXd y(m);
        measure([&](int j) {
            double sum = 0;
            if (op == 5) {
                y.noalias() = a[j] * x[j];
                consume_matrix(y, sum);
            } else if (op == 6) {
                c.noalias() = a[j] * b[j];
                consume_matrix(c, sum);
            } else {
                MatrixXd fresh = a[j] * b[j];
                consume_matrix(fresh, sum);
            }
            return sum;
        });
    }

    void systems(Input& input) const {
        std::array<MatrixXd, 2> a;
        std::array<std::vector<VectorXd>, 2> rhs;
        std::array<PartialPivLU<MatrixXd>, 2> prepared;
        for (int j = 0; j < 2; ++j) {
            a[j] = input.read<MatrixXd>(m,m);
            for (int i = 0; i < (op == 10 ? 1 : 16); ++i) rhs[j].push_back(input.read<VectorXd>(m,1));
            if (op == 9) prepared[j].compute(a[j]);
        }
        measure([&](int j) {
            double sum = 0;
            if (op == 8) {
                PartialPivLU<MatrixXd> lu(a[j]);
                VectorXd x = lu.solve(rhs[j][0]);
                consume_matrix(x, sum);
            } else if (op == 9) {
                for (const auto& b : rhs[j]) {
                    VectorXd x = prepared[j].solve(b);
                    double one = 0;
                    consume_matrix(x, one);
                    sum += one;
                }
            } else {
                LLT<MatrixXd> llt(a[j]);
                if (llt.info() != Success) throw std::runtime_error("LLT");
                VectorXd x = llt.solve(rhs[j][0]);
                consume_matrix(x, sum);
            }
            return sum;
        });
    }

    void probability(Input& input) const {
        std::array<MatrixXd,2> a{input.read<MatrixXd>(m,k),input.read<MatrixXd>(m,k)};
        MatrixXd out(m,k);
        measure([&](int j) {
            for (int i = 0; i < m; ++i) {
                auto row = a[j].row(i);
                auto dst = out.row(i);
                if (row.size() != dst.size() || !row.size()) throw std::runtime_error("forma");
                double maximum = row[0];
                for (double x : row) {
                    if (!std::isfinite(x)) throw std::runtime_error("dato");
                    if (x > maximum) maximum = x;
                }
                dst.array() = (row.array() - maximum).exp();
                double total = 0, correction = 0;
                for (double x : dst) {
                    double next = total + x;
                    correction += std::abs(total) >= std::abs(x) ? (total - next) + x : (x - next) + total;
                    total = next;
                }
                dst /= total + correction;
            }
            double sum = 0;
            consume_matrix(out, sum);
            return sum;
        });
    }
};

int main(int argc, char** argv) {
    if (argc == 2 && std::string(argv[1]) == "--simd") {
        std::cout << SimdInstructionSetsInUse() << '\n';
        return 0;
    }
    if (argc != 7) return 2;
    Input input(argv[1]);
    int reps = std::stoi(argv[6]);
    Trial t{std::stoi(argv[2]), std::stoi(argv[3]), std::stoi(argv[4]), std::stoi(argv[5]),
            reps == 0 ? 2 : reps, reps == 0};
    if (t.op <= 2) t.fixed3(input);
    else if (t.op == 3) t.fixed4<Matrix4d>(input);
    else if (t.op == 4) t.fixed4<Vector4d>(input);
    else if (t.op <= 7) t.products(input);
    else if (t.op <= 10) t.systems(input);
    else t.probability(input);
    return input.file.peek() == std::ifstream::traits_type::eof() ? 0 : 2;
}
