/*
 * Offline ROS 2 transport regression. Uses only test namespaces, fabricated
 * packets, and a network namespace without any physical network devices.
 * Does not construct the controller, the hardware driver, or the UDP server.
 */
#include "ros_link.hpp"
#include <rclcpp/rclcpp.hpp>
#include <drdds/msg/joints_data.hpp>
#include <drdds/msg/joints_data_cmd.hpp>
#include <drdds/msg/imu_data.hpp>
#include <drdds/msg/battery_data.hpp>
#include <drdds/msg/steer.hpp>
#include <std_msgs/msg/string.hpp>
#include <array>
#include <chrono>
#include <iostream>
#include <thread>

namespace {
void verify(bool pass,const char *what){if(!pass)throw std::runtime_error(what);}
template<class T> void checkInput(const s10_ros::Node &n,const char* topic,
                  s10_ros::Profile profile,const rclcpp::QoS& qos,const T& sample){
    int num=0;
    auto sub=s10_ros::bind<T>(n,topic,profile,[&](std::shared_ptr<T> value){
        verify(*value==sample,"input values differ");
        ++num;
    });
    auto q=sub->get_actual_qos().get_rmw_qos_profile();
    auto wanted=qos.get_rmw_qos_profile();
    verify(q.reliability==wanted.reliability&&q.history==wanted.history&&q.depth==wanted.depth&&
           q.durability==wanted.durability,"input QoS mismatch");
    auto pub=n->create_publisher<T>(topic,qos);
    for(int k=0;k<150&&!num;k++){
        pub->publish(sample);
        std::this_thread::sleep_for(std::chrono::milliseconds(8));
        s10_ros::run_some(n);
    }
    verify(num>0,"no data received");
    std::cout<<"PASS typed input "<<topic<<" depth="<<q.depth<<" count="<<num<<"\n";
}
void runTest(){
    auto n=s10_ros::make_node();
    verify(std::string(n->get_name())=="rl_deploy","node name mismatch");
    namespace msg=drdds::msg;
    auto rx=s10_ros::Profile::reliable;
    msg::JointsData joints;
    joints.header.frame_id=420;
    joints.data.joints_data.at(0).data_id=11;
    joints.data.joints_data.at(15).status_word=101;
    checkInput(n,"/sdk_build_check/fake_joints",s10_ros::Profile::best_effort,rclcpp::QoS(10).best_effort(),joints);
    msg::ImuData imu;imu.header.frame_id=911;imu.data.acc_z=.875f;
    checkInput(n,"/sdk_build_check/fake_imu",s10_ros::Profile::sensor,rclcpp::SensorDataQoS(),imu);
    msg::BatteryData battery;battery.data.resize(2);battery.data[1].battery_level=65;
    checkInput(n,"/sdk_build_check/fake_battery",rx,rclcpp::QoS(10),battery);
    msg::Steer steering;steering.header.frame_id=231;
    checkInput(n,"/sdk_build_check/fake_steer",rx,rclcpp::QoS(10),steering);
    std_msgs::msg::String txt;txt.data="middleware regression sample";
    checkInput(n,"/sdk_build_check/fake_text",rx,rclcpp::QoS(10),txt);
    msg::JointsDataCmd marker;marker.header.frame_id=2707;
    marker.data.joints_data[7].data_id=811;
    int got=0;
    auto sub=n->create_subscription<msg::JointsDataCmd>("/sdk_build_check/outgoing",10,
        [&](msg::JointsDataCmd::SharedPtr val){verify(*val==marker,"output mismatch");++got;});
    s10_ros::Topic<msg::JointsDataCmd> commands(n,"/sdk_build_check/outgoing");
    for(int k=0;k<150&&!got;++k){
        commands.publish(marker);
        std::this_thread::sleep_for(std::chrono::milliseconds(8));
        s10_ros::run_some(n);
    }
    verify(got>0,"no outgoing marker");
    verify(std::abs(s10_ros::seconds(43,500000000)-43.5)<1.e-8,"timestamp conversion");
    std::cout<<"PASS typed output count="<<got<<" timestamp=43.5\n";
}
}
int main(){
    try{
        s10_ros::initialize();
        verify(s10_ros::running(),"ROS not running");
        runTest();
        s10_ros::shutdown();
        std::cout<<"PASS ROS 2 round trip in an isolated namespace\n";
    }catch(const std::exception& e){
        std::cerr<<"FAILED: "<<e.what()<<std::endl;
        if(s10_ros::running())s10_ros::shutdown();
        return 1;
    }
}
