cmake_minimum_required(VERSION 3.16)

# The shared component is a pure data format (rlcsi_wire) plus the sender MAC (rlcsi_link.h).
set(EXTRA_COMPONENT_DIRS "${CMAKE_CURRENT_LIST_DIR}/../components")

include($ENV{IDF_PATH}/tools/cmake/project.cmake)
project(rlcsi_sender)
