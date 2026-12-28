// QR con pivoteo y una carga. Los dos bancos se convierten antes de medir.
#include <Eigen/QR>
#include <bit>
#include <chrono>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <vector>

static_assert(EIGEN_WORLD_VERSION == 3 && EIGEN_MAJOR_VERSION == 4 && EIGEN_MINOR_VERSION == 0);

int main(int argc, char** argv) {
    if (argc != 4 || std::endian::native != std::endian::little) return 2;
    const int n = std::stoi(argv[2]);
    const int reps = std::stoi(argv[3]);
    if (n < 1 || n > 4096 || reps < 0) return 2;
    std::ifstream source(argv[1], std::ios::binary);
    std::vector<double> values(2 * n * (n + 1));
    if (!source.read(reinterpret_cast<char*>(values.data()), values.size() * sizeof(double))
            || source.peek() != EOF) return 3;
    Eigen::MatrixXd matrices[2];
    Eigen::VectorXd rhs[2];
    using Rows = Eigen::Matrix<double, Eigen::Dynamic, Eigen::Dynamic, Eigen::RowMajor>;
    for (int j = 0; j < 2; ++j) {
        const auto data = values.data() + j * n * (n + 1);
        matrices[j] = Eigen::Map<const Rows>(data, n, n);
        rhs[j] = Eigen::Map<const Eigen::VectorXd>(data + n * n, n);
    }
    double total = 0.;
    const auto start = std::chrono::steady_clock::now();
    for (int j = 0; j < (reps ? reps : 2); ++j) {
        Eigen::ColPivHouseholderQR<Eigen::MatrixXd> qr(matrices[j % 2]);
        if (qr.rank() != n) return 4;
        const Eigen::VectorXd answer = qr.solve(rhs[j % 2]);
        double sum = 0.;
        for (auto v : answer) {
            if (!reps) std::cout << std::bit_cast<std::uint64_t>(v) << '\n';
            sum += v;
        }
        total += sum;
    }
    const auto elapsed = std::chrono::steady_clock::now() - start;
    if (reps) std::cout << std::chrono::duration_cast<std::chrono::nanoseconds>(elapsed).count()
                        << ' ' << std::bit_cast<std::uint64_t>(total) << '\n';
}
