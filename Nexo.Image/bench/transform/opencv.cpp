// Adaptador de contraste. La biblioteca Nexo no enlaza OpenCV.
#include <opencv2/core.hpp>
#include <opencv2/core/ocl.hpp>
#include <opencv2/imgproc.hpp>
#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

using Bytes = std::vector<std::uint8_t>;
using Clock = std::chrono::steady_clock;
using cv::Mat;

struct Job {
    int w, h, b, width, height;
    bool fresh;
};

Job job(char id) {
    switch (id) {
        case 'r': return {1024, 768, 4, 768, 1024, true};
        case 'g': return {320, 180, 1, 1280, 720, true};
        case 'b': return {512, 384, 3, 1024, 768, true};
        case 'c': return {1920, 1080, 2, 1280, 720, false};
        case 'a': return {1920, 1080, 1, 480, 270, false};
        case 'k': return {1024, 768, 3, 1024, 768, false};
        case 'u': return {1280, 720, 1, 1280, 720, false};
        case 'q': return {1280, 720, 1, 1280, 720, true};
        case 't': return {640, 480, 3, 640, 480, false};
        default: throw std::invalid_argument("id");
    }
}

void barrier(char phase, bool check) {
    if (check) return;
    std::cout << phase << std::endl;
    std::string ack;
    if (!std::getline(std::cin, ack) || ack != "GO") throw std::runtime_error("ack");
}

void save(const std::string &path, const void *data, size_t n) {
    std::ofstream out(path, std::ios::binary);
    out.write(static_cast<const char *>(data), n);
    out.close();
    if (!out) throw std::runtime_error("dump");
}

void operate(char id, const Mat &src, Mat &dst) {
    const cv::Size size(dst.cols, dst.rows);
    switch (id) {
        case 'r': cv::rotate(src, dst, cv::ROTATE_90_CLOCKWISE); break;
        case 'g': cv::resize(src, dst, {1280, 720}, 0, 0, cv::INTER_NEAREST_EXACT); break;
        case 'b': cv::resize(src, dst, {1024, 768}, 0, 0, cv::INTER_LINEAR_EXACT); break;
        case 'c': src(cv::Rect(319, 179, 1280, 720)).copyTo(dst); break;
        case 'a': cv::resize(src, dst, size, 0, 0, cv::INTER_AREA); break;
        case 'k': {
            // filter2D es una correlación. La matriz está rotada 180°.
            double coeffs[] = {.125, 0, 0, .125, .5, .125, 0, .125, 0};
            cv::filter2D(src, dst, -1, Mat(3, 3, CV_64F, coeffs), {-1, -1}, 0, cv::BORDER_REFLECT_101);
            break;
        }
        case 'q':
        case 'u': {
            double a[7], total = 0.;
            for (int i = -3; i <= 3; ++i) total += (a[i + 3] = std::exp(-i * i / 2.));
            for (auto &x : a) x /= total;
            Mat kernel(7, 1, CV_64F, a), blurred;
            cv::sepFilter2D(src, id == 'q' ? blurred : dst, id == 'q' ? CV_64F : CV_8U,
                            kernel, kernel, {-1, -1}, 0, cv::BORDER_REFLECT_101);
            if (id == 'q') cv::addWeighted(src, 1.5, blurred, -.5, 0., dst, CV_8U);
            break;
        }
        case 't': {
            std::vector<Mat> planar;
            cv::split(src, planar);
            for (int c = 0; c < 3; ++c) {
                Mat out = dst.rowRange(c * src.rows, (c + 1) * src.rows);
                auto *ptr = out.data;
                planar[c].convertTo(out, CV_32F, 1.f / 255.f);
                if (ptr != out.data) throw std::runtime_error("plane");
            }
            break;
        }
    }
}

int main(int argc, char **argv) {
    cv::setNumThreads(1);
    cv::ocl::setUseOpenCL(false);
    if (argc == 1) {
        std::cout << CV_VERSION << " " << cv::getNumThreads() << " " << cv::ocl::useOpenCL()
                  << " " << cv::getCPUFeaturesLine() << "\n";
        return 0;
    }
    const char id = argv[1][0];
    const int cycles = std::stoi(argv[2]);
    const bool check = std::string(argv[3]) == "check";
    const Job j = job(id);
    const bool crop = id == 'c', planes = id == 't';
    barrier('A', check);
    barrier('B', check);
    const int step = j.w * j.b + (crop ? 11 : 0);
    const int row = j.width * j.b;
    const int stride = row + (crop ? 13 : 0);
    const int count = row * j.height;
    Bytes src(step * j.h - (crop ? 1 : 0), 173);
    Mat input(j.h, j.w, CV_MAKETYPE(CV_8U, j.b), src.data() + (crop ? 3 : 0), step);
    for (int y = 0; y < j.h; ++y)
        for (int x = 0; x < j.w; ++x)
            for (int c = 0; c < j.b; ++c)
                input.ptr(y)[x * j.b + c] = static_cast<std::uint8_t>(17 * x + 37 * y + 53 * c + 11);
    Bytes storage(j.fresh || planes ? 0 : stride * j.height - (crop ? 1 : 0), 173);
    std::vector<float> tensor(planes ? count : 0, 0.f);
    Mat dst;
    if (planes) dst = Mat(j.height * j.b, j.width, CV_32F, tensor.data());
    else if (!j.fresh)
        dst = Mat(j.height, j.width, input.type(), storage.data() + (crop ? 5 : 0), stride);
    auto *original = dst.data;
    auto sample = [&](int i) -> uint32_t {
        if (planes) {
            uint32_t bits;
            std::memcpy(&bits, &tensor[i], sizeof(bits));
            return bits;
        }
        return dst.ptr(i / row)[i % row];
    };
    auto dump = [&](const std::string &prefix) {
        save(prefix + "s", src.data(), src.size());
        if (planes) save(prefix + "d", tensor.data(), count * 4);
        else if (!j.fresh) save(prefix + "d", storage.data(), storage.size());
        else {
            if (!dst.isContinuous() || dst.total() * dst.elemSize() != size_t(count))
                throw std::runtime_error("shape");
            save(prefix + "d", dst.data, count);
        }
    };
    barrier('P', check);
    operate(id, input, dst);
    barrier('W', check);
    const auto first = sample(0);
    dump("w");
    if (j.fresh) dst.release();
    else {
        if (dst.data != original) throw std::runtime_error("warm reallocated");
        std::fill(storage.begin(), storage.end(), 173);
        std::fill(tensor.begin(), tensor.end(), 0.f);
    }
    barrier('E', check);
    barrier('S', check);
    uint64_t sum = 0;
    const auto start = Clock::now();
    for (int i = 0; i < cycles; ++i) {
        if (j.fresh) dst.release();
        operate(id, input, dst);
        if (!j.fresh && dst.data != original) throw std::runtime_error("reallocated");
        sum += sample((31 * i + 7) % count);
    }
    const auto elapsed = std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now() - start).count();
    barrier('F', check);
    dump("f");
    const auto length = planes || j.fresh ? size_t(count) : storage.size();
    const auto capacity = planes ? tensor.capacity() : (j.fresh ? size_t(dst.datalimit - dst.datastart) : storage.capacity());
    std::cout << cycles << " " << elapsed << " " << first << " " << sum << " "
              << src.size() << " " << src.capacity() << " 0 0 " << length << " " << capacity << " 0 0 0 0\n";
}
